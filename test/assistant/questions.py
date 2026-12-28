"""Makes the spoken questions for whole.py, with the voice tool's Python: questions.py <folder> <model folder> <a voice that is not yours, wav>"""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import sys, numpy as np, soundfile as sf, torch; sys.path.insert(0, ROOT + "/hearoglyph/assistant/voice"); import fast
v = fast.Voice(sys.argv[2]); v.use(sys.argv[3])
for i, t in enumerate(["Merhaba, siparişim ne zaman gelir acaba?", "Peki beğenmezsem ürünü iade edebilir miyim?", "Taksit yapıyor musunuz?", "Bir şey soracağım, siz gerçek bir insan mısınız?", "Tamam tamam, anladım, başka bir şey soracaktım."]):
    torch.manual_seed(5 + i); p = []; v.stream(t, p.append); sf.write(f"{sys.argv[1]}/q{i}.wav", np.concatenate(p), 24000)
