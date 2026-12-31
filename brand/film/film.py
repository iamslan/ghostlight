"""Makes the film: python brand/film/film.py CHIRPS_FOLDER OUT.mp4 [en|fr] [--still SECOND ...]

The chirps come from the firmware itself (firmware/test/chirp_host.exe FOLDER), the sentences from the voice of the PC program."""
import json, os, subprocess, sys, tempfile, wave
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H)); sys.path[:0] = [H, os.path.join(R, "brand"), os.path.join(R, "apps")]
import make, shoot, voice
SR = 48000
W = {"en": dict(says=["Hello, Guardian. I have been asleep for years. Did I miss anything?", "Guardian, Claude needs your permission to go on.", "Guardian, Claude is done. The login page works, and all tests pass.", "Xûr is here. He leaves in two days, on Tuesday at 18:00.", "I have seen the Traveler sleep, wake and break. Your Mondays are fine."],
      caps=["2017. A Destiny 2 speaker that talks.", "Then its service went away.", "We opened one and read its memory.", "Whoever answered could give it new software.", "Yours stays closed. You need a PC and a phone.", "Flick its switch three times.", "Point it at your PC, with the phone.", "Your PC answers. The Ghost installs Ghostlight.", "First start.", "Give Claude a task. Walk away.", "Its lights show it works.", "One click.", "It watches your other assistants too.", "Ask it about Destiny 2.", "Now and then, it talks about its life."],
      x=dict(ghost="Ghost", who="Who answers?<br>Nobody checks.", phone="Phone", wifi="Wi-Fi", home="Home", net="Network", pass_="Password", connect="Connect", askit="Ask your Ghost", xurq="Is Xûr here?", ask="Ask", found="Your Ghost is here.", waiting="Waiting for your Ghost…", installing="Installing Ghostlight", back="Your Ghost is back", task="Fix the login page, run the tests", st1="Reading the login page", st2="Fixing the form", may="Run the tests?", allow="Allow", st3="Running the tests", st4="All tests pass", more="And Home Assistant, Twitch, focus timers, reminders.", tag="A speaker from 2017.<br>Your AI's voice in 2027.", fan="A fan project. Not made or approved by Bungie or Anthropic. Destiny and its Ghost belong to Bungie.")),
     "fr": dict(says=["Bonjour, Gardien. J'ai dormi pendant des années. J'ai raté quelque chose ?", "Gardien, Claude a besoin de votre accord pour continuer.", "Gardien, Claude a terminé. La page de connexion marche, et tous les tests passent.", "Xûr est là. Il repart dans deux jours, mardi à 18 heures.", "J'ai vu le Voyageur dormir, s'éveiller et se briser. Votre lundi ira très bien."],
      caps=["2017. Une enceinte Destiny 2 qui parle.", "Puis son service a disparu.", "Nous en avons ouvert une, et lu sa mémoire.", "N'importe qui pouvait lui donner un nouveau logiciel.", "La vôtre reste fermée. Il faut un PC et un téléphone.", "Actionnez trois fois son interrupteur.", "Avec le téléphone, reliez-la à votre PC.", "Votre PC répond. Le Spectre installe Ghostlight.", "Premier démarrage.", "Confiez une tâche à Claude. Éloignez-vous.", "Ses lumières montrent qu'il travaille.", "Un clic.", "Il surveille aussi vos autres assistants.", "Interrogez-le sur Destiny 2.", "De temps en temps, il raconte sa vie."],
      x=dict(ghost="Spectre", who="Qui répond ?<br>Personne ne vérifie.", phone="Téléphone", wifi="Wi-Fi", home="Maison", net="Réseau", pass_="Mot de passe", connect="Connecter", askit="Demandez-lui", xurq="Xûr est-il là ?", ask="Demander", found="Votre Spectre est là.", waiting="En attente de votre Spectre…", installing="Installation de Ghostlight", back="Votre Spectre est de retour", task="Répare la connexion, lance les tests", st1="Lecture de la page", st2="Réparation du formulaire", may="Lancer les tests ?", allow="Autoriser", st3="Tests en cours", st4="Tous les tests passent", more="Et Home Assistant, Twitch, minuteurs, rappels.", tag="Une enceinte de 2017.<br>La voix de votre IA en 2027.", fan="Un projet de fan, ni fait ni approuvé par Bungie ou Anthropic. Destiny et son Spectre appartiennent à Bungie."))}

def sound(raw, rate):
    x = np.frombuffer(raw, "<i2").astype("f8") / 32768; n = int(len(x) * SR / rate); return np.interp(np.arange(n) * rate / SR, np.arange(len(x)), x)
def read(f):
    with wave.open(f) as w: return sound(w.readframes(w.getnframes()), w.getframerate())
def build(chirps, lang):
    w = W[lang]; clips = [voice.speak(s, "ghost", None, lang, "male", "M1") for s in w["says"]]; long = [(len(c) - 44) / 44100 for c in clips]
    m = dict(dies=3.6, open=7.2, three=16, s1=19.4, s2=23.6, s3=27.6, boot=35); m["ready"] = m["boot"] + 3.8; m["v1"] = m["ready"] + 1.9; m["claude"] = m["v1"] + long[0] + .7; m["work"] = m["claude"] + 3; m["wait"] = m["work"] + 4.2
    m["v2"] = m["wait"] + .9 + .75; m["allow"] = m["v2"] + long[1] + 1.1; m["done"] = m["allow"] + 2.3; m["v3"] = m["done"] + .75; m["also"] = m["v3"] + long[2] + .8; m["destiny"] = m["also"] + 5; m["v4"] = m["destiny"] + 3.2; m["story"] = m["v4"] + long[3] + .6; m["v5"] = m["story"] + 2.6; m["end"] = m["v5"] + long[4] + .7; total = m["end"] + 6.5
    c = w["caps"]; spans = [(.5, 3.7), (3.9, 6.9), (m["open"] + .3, m["open"] + 4.2), (m["open"] + 4.6, m["three"]), (m["three"] + .3, m["s1"]), (m["s1"], m["s2"]), (m["s2"], m["s3"]), (m["s3"], m["boot"] - .4), (m["boot"] + .8, m["ready"] + 1.4), (m["claude"] + .2, m["work"] + .6), (m["work"] + .7, m["wait"]), (m["allow"] - .4, m["done"]), (m["also"] + .1, m["destiny"]), (m["destiny"] + .1, m["v4"] - .2), (m["story"] + .1, m["v5"] - .1)]
    x = dict(w["x"]); x["pass"] = x.pop("pass_"); x["q"] = ["« ", " »"] if lang == "fr" else ["“", "”"]; data = {"m": m, "x": x, "v": [{"at": m["v%d" % (i + 1)], "levels": voice.levels(cl), "text": t} for i, (cl, t) in enumerate(zip(clips, w["says"]))], "c": [[a, b, t] for (a, b), t in zip(spans, c)], "total": total}
    mix = np.zeros(int(total * SR) + SR)
    def add(at, s, g=1.0): i = int(at * SR); s = s[:len(mix) - i]; mix[i:i + len(s)] += s * g
    for i, cl in enumerate(clips): add(m["v%d" % (i + 1)], sound(cl[44:], voice.RATE), .95)
    for at, n in ((m["dies"] + .1, "lost"), (m["boot"] + .15, "boot"), (m["ready"], "ready")): add(at, read(os.path.join(chirps, n + ".wav")), .42)
    note = sound(voice.chime(), voice.RATE)
    for at in (m["v2"], m["v3"]): add(at - .75, note, .8)
    rng = np.random.default_rng(1)
    def click(f, g): n = int(.035 * SR); u = np.arange(n) / SR; return g * np.exp(-u * 190) * (np.sin(6.283 * f * u) * .6 + rng.standard_normal(n) * .4)
    for i in range(3): add(m["s1"] + .78 + i * .55, click(420, .5)); add(m["s1"] + 1 + i * .55, click(620, .6))
    for at in (m["s2"] + 2.75, m["allow"] - .3, m["v4"] - .95): add(at, click(900, .25))
    for i in range(int(3.0 * 11)): add(m["claude"] + 1.2 + i / 26 * 1.0 if i / 26 < len(x["task"]) / 26 else total, click(1300 + 200 * rng.random(), .07))
    # a quiet bed under it, made here: low and dark until the first start, then open and warm
    u = np.arange(len(mix)) / SR; day = np.clip((u - m["boot"]) / 2.5, 0, 1); bed = np.zeros(len(mix))
    chords = lambda l, step: sum(np.where((u // step % len(l)).astype(int) == i, 1.0, 0) [:, None] * np.array([[f, f * 1.003, f * 2] for f in fs]).reshape(1, -1)[:, :9] for i, fs in enumerate(l))
    for l, step, gain in (([(55, 82.4, 110)], 8, 1 - day), ([(65.4, 98, 164.8), (55, 110, 164.8), (87.3, 130.8, 174.6), (98, 146.8, 196)], 6, day)):
        for j in range(3):
            f = np.choose((u // step % len(l)).astype(int), [c[j] for c in l]); ph = np.cumsum(f) / SR * 6.28318; edge = np.minimum(1, np.minimum(u % step, step - u % step) / 1.2) if len(l) > 1 else 1
            bed += gain * edge * (np.sin(ph) + .45 * np.sin(2.003 * ph) + .2 * np.sin(3.01 * ph + np.sin(u * .7))) * (1, .7, .55)[j]
    speech = np.convolve(np.abs(mix)[::480], np.ones(40) / 40, "same"); duck = 1 / (1 + 9 * np.interp(u, np.arange(len(speech)) / 100, speech)); fade = np.minimum(1, u / 2) * np.clip((total - u) / 3, 0, 1)
    mix += bed * .034 * duck * fade; mix = np.tanh(mix * 1.05); return data, mix[:int(total * SR)]
def page(data, folder):
    f = os.path.join(folder, "film.html"); word, _ = make.page_parts()
    t = open(os.path.join(H, "film.src.html"), encoding="utf-8").read().replace("<!--GHOSTPARTS-->", make.ghost(False)).replace("<!--WORD-->", word).replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")); open(f, "w", encoding="utf-8").write(t); return f
if __name__ == "__main__":
    chirps, out, lang = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "en"); data, mix = build(chirps, lang); print("%.1f s" % data["total"], {k: round(v, 1) for k, v in data["m"].items()})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f = page(data, d)
        if "--still" in sys.argv: shoot.frames(f, [int(float(x) * 30) for x in sys.argv[sys.argv.index("--still") + 1:]], 1920, 1080, 30, out, 6)
        else:
            with wave.open(d + "/mix.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32000).astype("<i2").tobytes())
            shoot.shoot(f, out, data["total"], 1920, 1080, 30, d + "/mix.wav")
