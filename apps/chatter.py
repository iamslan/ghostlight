"""Now and then the Ghost says something on its own: news from your game when there is any, or a short remark. Our own lines, in its four languages.

A line is one plain thought. No joke at the end, and nothing about your game that Bungie did not tell us.

Only when it bothers nobody: not at night, not while it is muted or busy, not during a focus timer or a call, and only
while somebody is using this PC.
"""
import os, random, sys, time
from datetime import datetime, timedelta, timezone
import tongue
# how often: the shortest and the longest wait, in minutes
OFTEN = {"off": None, "some": (90, 200), "often": (25, 60)}
LINES = """
No contacts nearby.|Aucun contact à proximité.|Keine Kontakte in der Nähe.|Ningún contacto cerca.
What was that noise?|C'était quoi, ce bruit ?|Was war das für ein Geräusch?|¿Qué ha sido ese ruido?
I miss the Tower sometimes.|La Tour me manque, parfois.|Manchmal fehlt mir der Turm.|A veces echo de menos la Torre.
It's quiet. I'm still scanning.|C'est calme. Je continue de scanner.|Es ist ruhig. Ich scanne weiter.|Está tranquilo. Sigo escaneando.
I'm here if you need me.|Je suis là si vous avez besoin de moi.|Ich bin da, wenn du mich brauchst.|Estoy aquí si me necesitas.
Where are we going next, Guardian?|Où allons-nous ensuite, Gardien ?|Wohin gehen wir als Nächstes, Hüter?|¿Adónde vamos ahora, Guardián?
We should go back to the Moon some day.|Nous devrions retourner sur la Lune, un jour.|Wir sollten irgendwann wieder zum Mond.|Deberíamos volver a la Luna algún día.
I don't like how quiet the Hive are.|Je n'aime pas le silence de la Ruche.|Mir gefällt nicht, wie still die Schar ist.|No me gusta que la Colmena esté tan callada.
Did you clean your weapons?|Vous avez nettoyé vos armes ?|Hast du deine Waffen gereinigt?|¿Has limpiado tus armas?
I still think about the Vault of Glass.|Je repense souvent au Caveau de verre.|Ich denke noch oft an die Gläserne Kammer.|Todavía pienso en la Cámara de Cristal.
Be careful today.|Faites attention aujourd'hui.|Pass heute auf dich auf.|Ten cuidado hoy.
Did you see that light?|Vous avez vu cette lumière ?|Hast du das Licht gesehen?|¿Has visto esa luz?
It's good to be back with you.|C'est bon d'être de retour avec vous.|Schön, wieder bei dir zu sein.|Me alegro de volver a estar contigo.
Do you trust Xûr? I'm not sure I do.|Vous faites confiance à Xûr ? Moi, je ne sais pas.|Traust du Xûr? Ich bin mir nicht sicher.|¿Te fías de Xûr? Yo no lo sé.
Your fireteam would be glad to hear from you.|Votre escouade serait contente d'avoir de vos nouvelles.|Dein Einsatztrupp würde sich freuen, von dir zu hören.|Tu escuadra se alegraría de saber de ti.
I'd like to see the snow on Europa again.|J'aimerais revoir la neige d'Europe.|Ich würde gern wieder den Schnee auf Europa sehen.|Me gustaría volver a ver la nieve de Europa.
Tell me when you're ready.|Dites-moi quand on y va.|Sag mir, wenn du bereit bist.|Avísame cuando salgamos.
"""
MORNING = """
Good morning, Guardian.|Bonjour, Gardien.|Guten Morgen, Hüter.|Buenos días, Guardián.
Good morning. What's the plan today?|Bonjour. Quel est le plan, aujourd'hui ?|Guten Morgen. Was steht heute an?|Buenos días. ¿Cuál es el plan de hoy?
You're up. Good.|Vous êtes debout. Bien.|Du bist wach. Gut.|Ya estás en pie. Bien.
Good morning. I kept watch.|Bonjour. J'ai monté la garde.|Guten Morgen. Ich habe Wache gehalten.|Buenos días. He montado guardia.
"""
EVENING = """
It's late. I'll keep watch.|Il est tard. Je monte la garde.|Es ist spät. Ich halte Wache.|Es tarde. Yo vigilo.
Get some rest, Guardian.|Reposez-vous, Gardien.|Ruh dich aus, Hüter.|Descansa, Guardián.
We can finish this tomorrow.|On pourra finir ça demain.|Wir können das morgen fertig machen.|Podemos terminar esto mañana.
Nothing on my scanner tonight.|Rien sur mon scanner ce soir.|Heute Abend nichts auf meinem Scanner.|Nada en mi escáner esta noche.
"""
def table(s): return [dict(zip(tongue.LANGS, l.split("|"))) for l in s.strip().splitlines()]
ALL = {"any": table(LINES), "morning": table(MORNING), "evening": table(EVENING)}

def somebody_here():
    """True if this PC was used in the last five minutes and its microphone is free (nobody is in a call)."""
    if os.name != "nt": return True
    import ctypes, winreg
    class Last(ctypes.Structure): _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
    l = Last(ctypes.sizeof(Last), 0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)); clock = ctypes.windll.kernel32.GetTickCount; clock.restype = ctypes.c_uint
    if (clock() - l.time) % 2**32 > 300_000: return False
    def listening(path, deep=0):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                try:
                    if winreg.QueryValueEx(k, "LastUsedTimeStop")[0] == 0: return True
                except OSError: pass
                return deep < 2 and any(listening(path + "\\" + winreg.EnumKey(k, i), deep + 1) for i in range(winreg.QueryInfoKey(k)[0]))
        except OSError: return False
    return not listening(r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone")

class Chatter:
    def __init__(self, config, here=somebody_here, dice=random, notes=lambda now: {}): self.c, self.here, self.dice, self.notes, self.told, self.noted, self.next, self.mood = config, here, dice, notes, [], {}, None, None
    def note(self, now):
        """News from the game that was not told in the last twenty hours, or None."""
        new = {k: s for k, s in self.notes(now).items() if k not in self.noted or now - self.noted[k] > timedelta(hours=20)}
        if not new: return None
        k = self.dice.choice(sorted(new)); self.noted[k] = now; return new[k]
    def line(self, now=None):
        """News first, then a remark. No remark comes twice before every one was told."""
        s = self.note(now or datetime.now(timezone.utc))
        if s: return s
        part = "any"
        if now is not None and self.dice.random() < .5: h = now.astimezone().hour; part = "morning" if 7 <= h < 10 else "evening" if h >= 20 else "any"
        fresh = [(part, i) for i in range(len(ALL[part])) if (part, i) not in self.told]
        if not fresh: self.told = [t for t in self.told[-1:] if t[0] == part] + [t for t in self.told if t[0] != part]; fresh = [(part, i) for i in range(len(ALL[part])) if (part, i) not in self.told]
        pick = self.dice.choice(fresh); self.told.append(pick); return ALL[part][pick[1]][tongue.now_in()]
    def tick(self, now, free):
        """free(): may it speak right now? Returns a line when the moment has come."""
        often = OFTEN.get(self.c["chatter"])
        if self.mood != self.c["chatter"]: self.mood = self.c["chatter"]; self.next = None
        if often is None: return None
        if self.next is None or now - self.next > timedelta(hours=6): self.next = now + timedelta(minutes=self.dice.uniform(often[0] / 3, often[1] / 2)); return None      # just started, or the PC slept
        if now < self.next: return None
        if not (free() and self.here()): self.next = now + timedelta(minutes=self.dice.uniform(3, 10)); return None      # a bad moment: try again later
        self.next = now + timedelta(minutes=self.dice.uniform(*often)); return self.line(now)
