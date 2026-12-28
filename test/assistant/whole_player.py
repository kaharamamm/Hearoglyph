"""The other side: plays the questions on the silent output and notes when each one ended."""
import sys, time, wave, numpy as np, pyaudiowpatch as P
S = sys.argv[1]; p = P.PyAudio(); a = p.get_host_api_info_by_type(P.paWASAPI)["index"]
d = next(d for d in map(p.get_device_info_by_index, range(p.get_device_count())) if "Steam Streaming Speakers" in d["name"] and d["hostApi"] == a and d["maxOutputChannels"])
s = p.open(format=P.paFloat32, channels=2, rate=48000, output=True, output_device_index=d["index"]); quiet = lambda t: s.write(np.zeros(int(48000 * t) * 2, "f").tobytes())
quiet(1.5)
for i, gap in ((0, 11), (1, 10), (2, 10), (3, 3.6), (4, 6)):
    w = wave.open(f"{S}/q{i}.wav"); x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768; x = np.interp(np.arange(0, len(x), .5), np.arange(len(x)), x).astype("f")
    end = np.flatnonzero(np.abs(x) > .02)[-1]; s.write(np.repeat(x[:end], 2).tobytes()); open(S + "/ends.txt", "a").write("%d %.2f\n" % (i, time.time())); quiet(gap)
