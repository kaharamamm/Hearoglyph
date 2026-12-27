"""Every text on screen, in English and Turkish."""
import ctypes

EN = {
    "source_code": "Source code on GitHub",
    "src_them": "Computer sound",
    "src_me": "Microphone",
    "src_both": "Both",
    "them": "Them",
    "me": "Me",
    "copy_text": "Copy text",
    "no_mic": "No microphone found",
    "bad_mic": "Microphone not available. Check Windows' privacy settings",
    "history": "History",
    "history_empty": "What you copy is kept here until you close Hearoglyph.",
    "history_hint": "Click a text to copy it again. The list is gone when you close Hearoglyph.",
    "save": "Save as a file",
    "saved": "Saved",
    "save_error": "Could not be saved: {}",
    "keys": "Shortcut keys in every program: Ctrl+F9 copies, Ctrl+F10 turns listening on and off",
    "keys_taken": "Another program uses these keys",
    "copy": "Copy question", "copied": "Copied", "clear": "Clear", "top": "Keep on top", "settings": "Settings",
    "loading": "Loading the models", "listening": "Listening", "cpu": "Listening (graphics card not usable)",
    "off": "Not listening", "no_output": "No sound output found", "lost": "The sound output was lost, choose another",
    "bad_output": "This output could not be opened", "engine_error": "Stopped: {}",
    "any": "Any language", "close": "Close", "back": "Back",
    "setup_title": "Choose how it writes", "setup_text":
        "Hearoglyph writes down speech: what your computer plays, your microphone, or both. "
        "It works on this computer. The sound is not saved and never leaves it.",
    "setup_first": "The speech models are downloaded once, from their official sources.",
    "consent": "Let the people you talk to know that you use it.",
    "best": "Most accurate", "best_text": "The large model writes the final text. Best with noise and accents. NVIDIA, 6 GB or more.",
    "fast": "Fast", "fast_text": "Final text about a second sooner, a little less accurate with noise. NVIDIA, 4 GB or more.",
    "light": "Without a graphics card", "light_text": "A small model that runs on the processor. Works everywhere, but slower and with more mistakes.",
    "for_you": "suits this computer", "to_get": "{} to download", "have": "already downloaded",
    "download": "Download", "use": "Use this", "cancel": "Pause", "resume": "Continue",
    "progress": "{} of {}", "speed": "{}/s", "checking": "Checking the files",
    "no_space": "There is not enough free space on drive {}. {} is needed.",
    "net_error": "The download stopped: {}. What has arrived is kept, you can continue.",
    "ui_language": "Language of the app", "quality": "How it writes", "change": "Change",
    "about": "About", "version": "Version {}", "made_by": "Made by", "licence": "Read the licence",
    "notices": "Open-source licences", "contact": "Permissions and security reports",
    "l1": "Free to use, also for paid work.", "l2": "You may read the code.",
    "l3": "Changing, copying or selling it needs permission.",
    "parts": "Built with faster-whisper, CTranslate2, OpenAI's Whisper models, Silero VAD and PyAudioWPatch.",
    "data": "Your data", "data_text": "Sound is never saved, text only when you save it. Models and settings are in", "open": "Open the folder",
}
TR = {
    "source_code": "Kaynak kodu GitHub'da",
    "src_them": "Bilgisayar sesi",
    "src_me": "Mikrofon",
    "src_both": "İkisi birden",
    "them": "Karşı taraf",
    "me": "Ben",
    "copy_text": "Metni kopyala",
    "no_mic": "Mikrofon bulunamadı",
    "bad_mic": "Mikrofon açılamadı. Windows gizlilik ayarlarına bak",
    "history": "Geçmiş",
    "history_empty": "Kopyaladıkların Hearoglyph kapanana kadar burada durur.",
    "history_hint": "Yeniden kopyalamak için metne tıkla. Liste Hearoglyph kapanınca silinir.",
    "save": "Dosyaya kaydet",
    "saved": "Kaydedildi",
    "save_error": "Kaydedilemedi: {}",
    "keys": "Her programda kısayol tuşları: Ctrl+F9 kopyalar, Ctrl+F10 dinlemeyi açıp kapatır",
    "keys_taken": "Bu tuşları başka bir program kullanıyor",
    "copy": "Soruyu kopyala", "copied": "Kopyalandı", "clear": "Temizle", "top": "Üstte tut", "settings": "Ayarlar",
    "loading": "Modeller yükleniyor", "listening": "Dinliyor", "cpu": "Dinliyor (ekran kartı kullanılamadı)",
    "off": "Dinlemiyor", "no_output": "Ses çıkışı bulunamadı", "lost": "Ses çıkışı kayboldu, başka birini seç",
    "bad_output": "Bu çıkış açılamadı", "engine_error": "Durdu: {}",
    "any": "Her dil", "close": "Kapat", "back": "Geri",
    "setup_title": "Nasıl yazacağını seç", "setup_text":
        "Hearoglyph konuşmayı yazıya döker: bilgisayardan gelen sesi, mikrofonunu veya ikisini birden. "
        "Bu bilgisayarda çalışır. Ses kaydedilmez ve dışarı gönderilmez.",
    "setup_first": "Konuşma modelleri bir kez, resmi kaynaklarından indirilir.",
    "consent": "Konuştuğun kişilere kullandığını haber ver.",
    "best": "En doğru", "best_text": "Kesin metni büyük model yazar. Gürültü ve aksanda en iyisi. 6 GB ve üstü NVIDIA.",
    "fast": "Hızlı", "fast_text": "Metin bir saniye erken oturur, gürültüde biraz daha çok hata yapar. 4 GB ve üstü NVIDIA.",
    "light": "Ekran kartı olmadan", "light_text": "İşlemcide çalışan küçük model. Her yerde çalışır, daha yavaştır ve daha çok hata yapar.",
    "for_you": "bu bilgisayara uygun", "to_get": "{} indirilecek", "have": "indirilmiş",
    "download": "İndir", "use": "Bunu kullan", "cancel": "Duraklat", "resume": "Devam et",
    "progress": "{} / {}", "speed": "{}/sn", "checking": "Dosyalar kontrol ediliyor",
    "no_space": "{} sürücüsünde yeterli boş yer yok. {} gerekiyor.",
    "net_error": "İndirme durdu: {}. İnen kısım duruyor, devam edebilirsin.",
    "ui_language": "Uygulamanın dili", "quality": "Nasıl yazıyor", "change": "Değiştir",
    "about": "Hakkında", "version": "Sürüm {}", "made_by": "Yapan", "licence": "Lisansı oku",
    "notices": "Açık kaynak lisansları", "contact": "İzinler ve güvenlik bildirimleri",
    "l1": "Kullanımı ücretsiz, ücretli işlerde de.", "l2": "Kodunu okuyabilirsin.",
    "l3": "Değiştirmek, kopyalamak veya satmak izin ister.",
    "parts": "faster-whisper, CTranslate2, OpenAI'ın Whisper modelleri, Silero VAD ve PyAudioWPatch ile yapıldı.",
    "data": "Verilerin", "data_text": "Ses hiç kaydedilmez, metin yalnız sen kaydedersen. Modeller ve ayarlar burada:", "open": "Klasörü aç",
}
# Speech languages, by their own names.
SPEECH = {
    "العربية": "ar", "Čeština": "cs", "Dansk": "da", "Deutsch": "de", "Ελληνικά": "el", "English": "en",
    "Español": "es", "فارسی": "fa", "Suomi": "fi", "Français": "fr", "हिन्दी": "hi", "Magyar": "hu",
    "Bahasa Indonesia": "id", "Italiano": "it", "日本語": "ja", "한국어": "ko", "Nederlands": "nl", "Norsk": "no",
    "Polski": "pl", "Português": "pt", "Română": "ro", "Русский": "ru", "Svenska": "sv", "Türkçe": "tr",
    "Українська": "uk", "Tiếng Việt": "vi", "中文": "zh",
}


def windows_language():
    try:
        return "tr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x1F else "en"
    except (AttributeError, OSError):
        return "en"
