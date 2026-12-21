"""Bounded Standard MIDI File reader/writer for symbolic composition.

Supports SMF format 0 and 1, PPQ timing, running status, tempo/time-signature
metadata, program changes, overlapping notes, and note-on velocity zero.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from pathlib import Path
import struct
from typing import Any

from .core import NoteEvent, Track, Song, KeySignatureEvent, parse_key

MAX_MIDI_BYTES = 64 * 1024 * 1024
MAX_TRACKS = 256
MAX_EVENTS = 1_000_000
MAX_TRACK_BYTES = 32 * 1024 * 1024

@dataclass(frozen=True)
class MidiFile:
    format: int
    ticks_per_quarter: int
    tracks: tuple[dict[str, Any], ...]

def _vlq(value: int) -> bytes:
    if value < 0 or value > 0x0FFFFFFF: raise ValueError("MIDI delta is outside VLQ range")
    buffer=value & 0x7F
    out=bytearray()
    while True:
        value >>= 7
        if value:
            buffer <<= 8; buffer |= ((value & 0x7F) | 0x80)
        else: break
    while True:
        out.append(buffer & 0xFF)
        if buffer & 0x80: buffer >>= 8
        else: break
    return bytes(out)

def _read_vlq(data: bytes, offset: int) -> tuple[int,int]:
    value=0
    for _ in range(4):
        if offset>=len(data): raise ValueError("truncated MIDI variable-length quantity")
        byte=data[offset]; offset+=1
        value=(value<<7)|(byte&0x7F)
        if not byte&0x80: return value,offset
    raise ValueError("MIDI variable-length quantity exceeds four bytes")

def _chunk(data: bytes, offset: int) -> tuple[bytes,bytes,int]:
    if offset+8>len(data): raise ValueError("truncated MIDI chunk header")
    kind=data[offset:offset+4]; length=struct.unpack(">I",data[offset+4:offset+8])[0]
    end=offset+8+length
    if end>len(data): raise ValueError("MIDI chunk length exceeds file bounds")
    return kind,data[offset+8:end],end

def read_midi(path: str | Path) -> MidiFile:
    target=Path(path)
    if target.is_symlink() or not target.is_file(): raise ValueError("MIDI path must be a regular non-symlink file")
    size=target.stat().st_size
    if size<14 or size>MAX_MIDI_BYTES: raise ValueError("MIDI file size is outside allowed bounds")
    data=target.read_bytes()
    kind,header,offset=_chunk(data,0)
    if kind!=b"MThd" or len(header)<6: raise ValueError("missing or invalid MIDI header")
    fmt,ntracks,division=struct.unpack(">HHH",header[:6])
    if fmt not in (0,1): raise ValueError("only MIDI format 0 and 1 are supported")
    if not 1<=ntracks<=MAX_TRACKS: raise ValueError("MIDI track count is outside allowed bounds")
    if division&0x8000: raise ValueError("SMPTE MIDI timing is not supported; PPQ required")
    if not 24<=division<=9600: raise ValueError("MIDI PPQ is outside allowed bounds")
    tracks=[]; total_events=0
    for track_index in range(ntracks):
        chunk,payload,offset=_chunk(data,offset)
        if chunk!=b"MTrk" or len(payload)>MAX_TRACK_BYTES: raise ValueError("invalid or oversized MIDI track")
        events=[]; pos=0; tick=0; running=None
        while pos<len(payload):
            delta,pos=_read_vlq(payload,pos); tick+=delta
            if tick>2**53: raise ValueError("MIDI absolute tick exceeds limit")
            if pos>=len(payload): raise ValueError("truncated MIDI event")
            status=payload[pos]
            if status<0x80:
                if running is None: raise ValueError("MIDI running status without prior channel status")
                status=running
            else:
                pos+=1
                if status<0xF0: running=status
                elif status not in (0xF0,0xF7): running=None
            if status==0xFF:
                if pos>=len(payload): raise ValueError("truncated MIDI meta event")
                meta_type=payload[pos]; pos+=1
                length,pos=_read_vlq(payload,pos)
                if pos+length>len(payload): raise ValueError("truncated MIDI meta payload")
                value=payload[pos:pos+length]; pos+=length
                if meta_type==0x2F: break
                if meta_type==0x51 and length==3:
                    micros=int.from_bytes(value,"big")
                    if micros: events.append({"tick":tick,"type":"tempo","bpm":60_000_000/micros})
                elif meta_type==0x58 and length>=2:
                    events.append({"tick":tick,"type":"time_signature","numerator":value[0],"denominator":2**value[1]})
                elif meta_type==0x59 and length==2:
                    signed_sf = value[0] - 256 if value[0] >= 128 else value[0]
                    events.append({"tick":tick,"type":"key_signature","sharps_flats":signed_sf,
                                   "mode":"minor" if value[1] else "major"})
                elif meta_type==0x03:
                    events.append({"tick":tick,"type":"track_name","name":value.decode("utf-8","replace")[:256]})
                continue
            if status in (0xF0,0xF7):
                length,pos=_read_vlq(payload,pos)
                if pos+length>len(payload): raise ValueError("truncated sysex event")
                pos+=length; continue
            command=status&0xF0; channel=status&0x0F
            width=1 if command in (0xC0,0xD0) else 2
            if pos+width>len(payload): raise ValueError("truncated channel event")
            if payload[pos]>=0x80 or (width==2 and payload[pos+1]>=0x80):
                raise ValueError(f"invalid MIDI data byte at offset {pos}: {payload[pos:pos+width].hex()} (status=0x{status:02x}, running={running})")
            a=payload[pos]; b=payload[pos+1] if width==2 else 0; pos+=width
            if command==0x90 and b>0:
                events.append({"tick":tick,"type":"note_on","channel":channel,"pitch":a,"velocity":b})
            elif command==0x80 or (command==0x90 and b==0):
                events.append({"tick":tick,"type":"note_off","channel":channel,"pitch":a,"velocity":b})
            elif command==0xC0:
                events.append({"tick":tick,"type":"program","channel":channel,"program":a})
            total_events+=1
            if total_events>MAX_EVENTS: raise ValueError("MIDI event count exceeds safety limit")
        tracks.append({"events":events})
    if offset!=len(data): raise ValueError("unexpected trailing data after declared MIDI tracks")
    return MidiFile(fmt,division,tuple(tracks))

def midi_notes(midi: MidiFile) -> tuple[Track,...]:
    output=[]
    for track_index,track in enumerate(midi.tracks):
        events=track["events"]; name=f"Track {track_index+1}"; programs={}; active={}
        for event in events:
            if event["type"]=="track_name": name=event["name"]
            elif event["type"]=="program": programs[event["channel"]]=event["program"]
        notes_by_channel={}
        for event in events:
            if event["type"]=="note_on":
                key=(event["channel"],event["pitch"])
                notes_by_channel.setdefault(key,[]).append((event["tick"],event["velocity"]))
            elif event["type"]=="note_off":
                key=(event["channel"],event["pitch"]); queue=notes_by_channel.get(key)
                if not queue: continue
                start,velocity=queue.pop(0)
                if event["tick"]>start:
                    channel=event["channel"]
                    active.setdefault(channel,[]).append(NoteEvent(start,event["tick"]-start,event["pitch"],
                        velocity,channel,"drums" if channel==9 else name))
        for channel,notes in active.items():
            output.append(Track(name if len(active)==1 else f"{name} ch{channel}",channel,
                                programs.get(channel,0),tuple(sorted(notes,key=lambda n:(n.start,n.pitch)))))
    return tuple(output)

def _meta(kind: int, payload: bytes) -> bytes:
    return b"\xff"+bytes([kind])+_vlq(len(payload))+payload

def _track_chunk(events: list[tuple[int,int,bytes]]) -> bytes:
    events.sort(key=lambda item:(item[0],item[1]))
    body=bytearray(); previous=0
    for tick,priority,message in events:
        if tick<previous: raise ValueError("MIDI events are not ordered")
        body.extend(_vlq(tick-previous)); body.extend(message); previous=tick
    body.extend(b"\x00\xff\x2f\x00")
    return b"MTrk"+struct.pack(">I",len(body))+bytes(body)

def write_midi(song: Song, path: str | Path) -> Path:
    target=Path(path)
    if target.exists() or target.is_symlink(): raise FileExistsError("refusing to overwrite an existing MIDI output")
    if not target.parent.exists(): raise ValueError("output directory does not exist")
    conductor=[]
    for tempo in song.tempo_map:
        micros=round(60_000_000/tempo.bpm)
        if not 1<=micros<=0xFFFFFF: raise ValueError("tempo cannot be encoded in MIDI")
        conductor.append((tempo.tick,0,_meta(0x51,micros.to_bytes(3,"big"))))
    for ts in song.time_signatures:
        dd=int(math.log2(ts.denominator))
        conductor.append((ts.tick,0,_meta(0x58,bytes([ts.numerator,dd,24,8]))))
    fifths_by_pc = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: 7,
                    5: -1, 10: -2, 3: -3, 8: -4}
    for signature in song.key_signatures:
        tonic_pc = parse_key(signature.key)
        is_minor = signature.mode in ("natural_minor", "harmonic_minor", "melodic_minor")
        signature_pc = (tonic_pc + 3) % 12 if is_minor else tonic_pc
        sf = fifths_by_pc[signature_pc]
        conductor.append((signature.tick,0,_meta(0x59,bytes([sf & 0xFF,1 if is_minor else 0]))))
    fifths_by_pc = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: 7,
                    5: -1, 10: -2, 3: -3, 8: -4}
    for signature in song.key_signatures:
        tonic_pc = parse_key(signature.key)
        is_minor = signature.mode in ("natural_minor", "harmonic_minor", "melodic_minor")
        signature_pc = (tonic_pc + 3) % 12 if is_minor else tonic_pc
        sf = fifths_by_pc[signature_pc]
        conductor.append((signature.tick, 0, _meta(0x59, bytes([sf & 0xFF, 1 if is_minor else 0]))))
    tracks=[_track_chunk(conductor)]
    for track in song.tracks:
        events=[(0,0,_meta(0x03,track.name.encode("utf-8")[:255])),
                (0,1,bytes([0xC0|track.channel,track.program]))]
        for note in track.notes:
            events.append((note.start,3,bytes([0x90|note.channel,note.pitch,note.velocity])))
            events.append((note.start+note.duration,2,bytes([0x80|note.channel,note.pitch,0])))
        tracks.append(_track_chunk(events))
    header=b"MThd"+struct.pack(">IHHH",6,1,len(tracks),song.ticks_per_quarter)
    payload=header+b"".join(tracks)
    if len(payload)>MAX_MIDI_BYTES: raise ValueError("generated MIDI exceeds file-size limit")
    with target.open("xb") as handle: handle.write(payload)
    return target

def validate_midi(path: str | Path, expected_tracks: int | None = None) -> dict[str,Any]:
    parsed=read_midi(path)
    tracks=midi_notes(parsed)
    note_count=sum(len(track.notes) for track in tracks)
    if expected_tracks is not None and len(tracks)!=expected_tracks:
        raise ValueError(f"expected {expected_tracks} note tracks, found {len(tracks)}")
    return {"format":parsed.format,"ticks_per_quarter":parsed.ticks_per_quarter,
            "track_count":len(parsed.tracks),"note_track_count":len(tracks),
            "note_count":note_count,"duration_ticks":max((n.start+n.duration for t in tracks for n in t.notes),default=0)}
