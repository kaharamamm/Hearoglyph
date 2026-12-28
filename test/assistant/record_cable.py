"""What the other side would hear: records CABLE Output into <file> for <seconds>."""
import sys, wave, pyaudiowpatch as P
p = P.PyAudio(); w = p.get_host_api_info_by_type(P.paWASAPI)["index"]
d = next(d for d in map(p.get_device_info_by_index, range(p.get_device_count())) if d["name"].startswith("CABLE Output") and d["hostApi"] == w and not d.get("isLoopbackDevice"))
o = wave.open(sys.argv[1], "wb"); o.setnchannels(d["maxInputChannels"]); o.setsampwidth(2); o.setframerate(48000)
s = p.open(format=P.paInt16, channels=d["maxInputChannels"], rate=48000, input=True, input_device_index=d["index"], frames_per_buffer=960)
for _ in range(int(float(sys.argv[2]) * 50)): o.writeframes(s.read(960))
o.close()
