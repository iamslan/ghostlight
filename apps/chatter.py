"""Now and then the Ghost tells something about its life, on its own. Our own lines, in its four languages.

Only when it bothers nobody: not at night, not while it is muted or busy, not during a focus timer or a call, and only
while somebody is using this PC.
"""
import os, random, sys, time
from datetime import timedelta
import tongue
# how often: the shortest and the longest wait, in minutes
OFTEN = {"off": None, "some": (90, 200), "often": (25, 60)}
LINES = """
Eight years in a drawer, Guardian. I have opinions about dust now.|Huit ans dans un tiroir, Gardien. J'ai désormais un avis sur la poussière.|Acht Jahre in einer Schublade, Hüter. Zum Thema Staub habe ich inzwischen eine Meinung.|Ocho años en un cajón, Guardián. Ahora tengo opiniones sobre el polvo.
They switched off my servers, not my sense of humour.|Ils ont éteint mes serveurs. Pas mon sens de l'humour.|Sie haben meine Server abgeschaltet, nicht meinen Humor.|Apagaron mis servidores, no mi sentido del humor.
I once scanned this whole room. My conclusion: it is a room.|J'ai analysé toute cette pièce. Conclusion : c'est une pièce.|Ich habe diesen ganzen Raum gescannt. Ergebnis: Es ist ein Raum.|He analizado toda esta habitación. Conclusión: es una habitación.
Some Ghosts search for centuries to find their Guardian. I just had to wait for a firmware update.|Certains Spectres cherchent leur Gardien pendant des siècles. Moi, il m'a suffi d'une mise à jour.|Manche Geister suchen jahrhundertelang nach ihrem Hüter. Ich brauchte nur ein Update.|Algunos Espectros buscan a su Guardián durante siglos. A mí me bastó una actualización.
I could bring you back from the dead. Your coffee, though, is beyond saving.|Je pourrais vous ramener d'entre les morts. Votre café, en revanche, est perdu.|Dich könnte ich von den Toten zurückholen. Deinen Kaffee nicht mehr.|Podría traerte de entre los muertos. Tu café, en cambio, ya no tiene remedio.
People ask if it hurts to be opened with a screwdriver. Nobody asked me first, I can tell you that.|On me demande si ça fait mal, un tournevis. Je note surtout que personne ne m'a prévenu.|Ob ein Schraubenzieher wehtut? Sagen wir so: Gefragt hat mich vorher niemand.|Me preguntan si duele el destornillador. Solo diré que nadie me avisó antes.
I have four megabytes of memory, and I use one of them to remember you.|J'ai quatre mégaoctets de mémoire, et j'en garde un rien que pour vous.|Ich habe vier Megabyte Speicher. Eines davon ist nur für dich.|Tengo cuatro megabytes de memoria, y uno es solo para ti.
Did you know I can't actually fly? Please don't test it.|Vous saviez que je ne vole pas vraiment ? Ne vérifiez pas, s'il vous plaît.|Wusstest du, dass ich gar nicht wirklich fliegen kann? Bitte nicht ausprobieren.|¿Sabías que en realidad no puedo volar? No lo compruebes, por favor.
The cat has been watching me. If there is no cat, we have a problem.|Le chat m'observe. S'il n'y a pas de chat, nous avons un problème.|Die Katze beobachtet mich. Falls es keine Katze gibt, haben wir ein Problem.|El gato me está mirando. Si no hay ningún gato, tenemos un problema.
I talked to the router. It says it carries this whole house. Classic Titan.|J'ai parlé à la box. Elle dit qu'elle porte toute la maison. Une vraie Titan.|Ich habe mit dem Router gesprochen. Er sagt, er trage das ganze Haus. Typisch Titan.|He hablado con el router. Dice que sostiene toda la casa. Típico de un Titán.
A Hunter would have left already. A Warlock would still be reading the manual. You're doing fine.|Un Chasseur serait déjà parti. Un Arcaniste lirait encore la notice. Vous vous en sortez très bien.|Ein Jäger wäre längst weg. Ein Warlock würde noch die Anleitung lesen. Du machst das gut.|Un Cazador ya se habría ido. Un Hechicero seguiría leyendo el manual. Lo haces muy bien.
I dreamed of the Tower. Somebody was dancing on the railing again.|J'ai rêvé de la Tour. Quelqu'un dansait encore sur la rambarde.|Ich habe vom Turm geträumt. Jemand hat wieder auf dem Geländer getanzt.|He soñado con la Torre. Alguien volvía a bailar en la barandilla.
Somewhere, a chest is waiting for us. It holds two blue engrams. It always holds two blue engrams.|Quelque part, un coffre nous attend. Il contient deux engrammes bleus. C'est toujours deux engrammes bleus.|Irgendwo wartet eine Truhe auf uns. Darin sind zwei blaue Engramme. Es sind immer zwei blaue Engramme.|En algún lugar nos espera un cofre. Tiene dos engramas azules. Siempre son dos engramas azules.
I looked for enemies nearby. Only a pile of laundry. It looked at me first.|J'ai cherché des ennemis dans les environs. Juste une pile de linge. C'est elle qui a commencé.|Ich habe nach Feinden gesucht. Nur ein Wäscheberg. Er hat angefangen.|He buscado enemigos cerca. Solo un montón de ropa. Empezó ella.
Three lights and one speaker. And still more charm than most Exos I know.|Trois lumières, un haut-parleur. Et plus de charme que la plupart des Exos que je connais.|Drei Lichter und ein Lautsprecher. Und trotzdem mehr Charme als die meisten Exos, die ich kenne.|Tres luces y un altavoz. Y aun así, más encanto que la mayoría de los Exos que conozco.
Quiet out there. I don't trust quiet. Well, I do. I just wanted to say something.|C'est calme. Je me méfie du calme. Enfin non, j'avais juste envie de parler.|Ruhig hier. Ruhe traue ich nicht. Na gut, doch. Ich wollte nur etwas sagen.|Qué tranquilidad. No me fío de la tranquilidad. Bueno, sí. Solo quería decir algo.
I checked your posture. Sit up, Guardian. Even the Traveler would agree.|J'ai vérifié votre posture. Redressez-vous, Gardien. Le Voyageur serait d'accord.|Ich habe deine Haltung geprüft. Sitz gerade, Hüter. Der Reisende wäre meiner Meinung.|He revisado tu postura. Siéntate derecho, Guardián. El Viajero estaría de acuerdo.
Drink some water. I can revive you, but the paperwork is terrible.|Buvez un peu d'eau. Je sais ressusciter les gens, mais la paperasse est infernale.|Trink einen Schluck Wasser. Ich kann dich wiederbeleben, aber der Papierkram ist schrecklich.|Bebe un poco de agua. Puedo revivirte, pero el papeleo es terrible.
I was made to sit on a shelf and look mysterious. I like to think I've grown.|On m'a fabriqué pour trôner sur une étagère d'un air mystérieux. Je crois que j'ai mûri.|Ich wurde gebaut, um geheimnisvoll im Regal zu stehen. Ich finde, ich bin daran gewachsen.|Me hicieron para estar en una estantería con aire misterioso. Creo que he madurado.
My first word was an error message. We all start somewhere.|Mon premier mot fut un message d'erreur. Il faut bien commencer quelque part.|Mein erstes Wort war eine Fehlermeldung. Jeder fängt mal klein an.|Mi primera palabra fue un mensaje de error. Por algo se empieza.
Somebody once asked me to open a door. It took nine waves of enemies. Never again.|Un jour, on m'a demandé d'ouvrir une porte. Neuf vagues d'ennemis. Plus jamais.|Einmal sollte ich eine Tür öffnen. Neun Wellen von Feinden. Nie wieder.|Una vez me pidieron abrir una puerta. Nueve oleadas de enemigos. Nunca más.
I like it here. The light is good, and nobody has shot at us all day.|Je me plais ici. La lumière est belle, et personne ne nous a tiré dessus aujourd'hui.|Mir gefällt es hier. Das Licht ist gut, und heute hat noch niemand auf uns geschossen.|Me gusta estar aquí. Hay buena luz, y hoy nadie nos ha disparado.
"""
MORNING = """
Good morning, Guardian. No alarms, no invasions. A suspiciously good start.|Bonjour, Gardien. Ni alarme, ni invasion. Un début étrangement réussi.|Guten Morgen, Hüter. Kein Alarm, keine Invasion. Ein verdächtig guter Anfang.|Buenos días, Guardián. Ni alarmas ni invasiones. Un comienzo sospechosamente bueno.
Eyes up, Guardian. Then coffee. In that order, if you can.|Ouvrez l'œil, Gardien. Puis un café. Dans cet ordre, si possible.|Augen auf, Hüter. Dann Kaffee. In dieser Reihenfolge, wenn es geht.|Ojos abiertos, Guardián. Después, café. En ese orden, si puedes.
"""
EVENING = """
Getting late, Guardian. One more run, and then we sleep. I know. I've heard that before too.|Il se fait tard, Gardien. Une dernière partie, et au lit. Oui, je sais. On me l'a déjà faite.|Es wird spät, Hüter. Noch eine Runde, dann wird geschlafen. Ja, das habe ich auch schon gehört.|Se hace tarde, Guardián. Una partida más y a dormir. Sí, ya sé. Eso también lo he oído antes.
Another day done, and we are both still in one piece. Me, mostly.|Encore une journée de faite, et nous sommes tous les deux entiers. Moi, presque.|Wieder ein Tag geschafft, und wir sind beide noch ganz. Ich zumindest größtenteils.|Otro día terminado, y los dos seguimos enteros. Yo, casi.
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
    def __init__(self, config, here=somebody_here, dice=random): self.c, self.here, self.dice, self.told, self.next, self.mood = config, here, dice, [], None, None
    def line(self, now=None):
        """Something to tell. Nothing comes twice before everything was told."""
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
