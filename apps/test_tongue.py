"""The four languages, and the report file."""
import ast, glob, os, re, sys, tempfile
from datetime import datetime, timezone
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "tools")]
import journal, tongue
from tongue import ALL, LANGS, language, understand, use
from desk import Desk
from destiny import Destiny
n = 0
def ok(what, x):
    global n
    print("PASS" if x else "FAIL", what); n += 1
    if not x: sys.exit(1)
marks = lambda s: sorted(re.findall(r"\{\w+\}", s))
ok("every sentence exists in all four, with the same gaps", all(len(v) == 4 and all(v.values()) and all(marks(s) == marks(k) for s in v.values()) for k, v in ALL.items()))
missing = []
for f in ("destiny", "desk", "companion", "twitch", "assistant", "thinker", "server"):
    for x in ast.walk(ast.parse(open(os.path.join(H, f + ".py"), encoding="utf-8").read())):
        if isinstance(x, ast.Call) and getattr(x.func, "id", "") == "T":
            a = x.args[0]; todo = [a]
            while todo:
                a = todo.pop()
                if isinstance(a, ast.IfExp): todo += [a.body, a.orelse]
                elif isinstance(a, ast.Constant) and a.value not in ALL: missing.append((f, a.value))
        if isinstance(x, ast.Raise) and isinstance(x.exc, ast.Call) and getattr(x.exc.func, "id", "") == "LookupError" and x.exc.args and isinstance(x.exc.args[0], ast.Constant) and f in ("destiny", "companion") and x.exc.args[0].value not in ALL: missing.append((f, x.exc.args[0].value))
ok("no sentence was forgotten %s" % missing, not missing)
SAME = {"when is the weekly reset": ("Quand a lieu la réinitialisation ?", "Wann ist der Wochen-Reset?", "¿Cuándo es el reinicio semanal?"), "is xur here": ("Xûr est-il là ?", "Ist Xûr da?", "¿Está Xûr aquí?"), "what does xur sell": ("Que vend Xûr ?", "Was verkauft Xûr?", "¿Qué vende Xûr?"),
        "what is the nightfall": ("Quelle est la Nuit noire de la semaine ?", "Welcher Dämmerungsstrike läuft diese Woche?", "¿Qué Ocaso hay esta semana?"), "what is my power level": ("Quelle est ma puissance ?", "Wie hoch ist meine Power?", "¿Cuál es mi poder?"), "who is online": ("Qui est en ligne ?", "Wer ist online?", "¿Quién está en línea?"),
        "help": ("Que sais-tu faire ?", "Was kannst du?", "¿Qué sabes hacer?"), "focus for 25 minutes": ("concentration pendant vingt-cinq minutes", "Fokus für fünfundzwanzig Minuten", "concentración durante veinticinco minutos"), "stop focus": ("arrête la concentration", "Fokus beenden", "para la concentración"),
        "forget my reminders": ("oublie mes rappels", "lösche meine Erinnerungen", "borra mis recordatorios"), "what time is it": ("quelle heure est-il ?", "wie spät ist es?", "¿qué hora es?"), "thank you": ("merci", "danke", "gracias"), "tell me something": ("Raconte-moi une histoire", "Erzähl mir etwas", "Cuéntame algo"), "hello": ("Bonjour Spectre !", "Hallo Geist", "Hola"),
        "lore of Gjallarhorn": ("Raconte-moi la légende de Gjallarhorn", "Erzähl mir die Legende von Gjallarhorn", "Cuéntame la leyenda de Gjallarhorn"), "tell me about Gjallarhorn": ("Parle-moi de Gjallarhorn.", "Erzähl mir etwas über Gjallarhorn", "Háblame de Gjallarhorn"), "what is my guardian rank": ("Quel est mon rang de Gardien ?", "Was ist mein Hüterrang?", "¿Cuál es mi rango de Guardián?"),
        "what is my triumph score": ("Quel est mon score de triomphes ?", "Wie hoch ist meine Triumphpunktzahl?", "¿Cuál es mi puntuación de triunfos?"), "how is my clan": ("Comment va mon clan ?", "Wie geht es meinem Clan?", "¿Qué tal mi clan?"), "what are my career stats": ("Quelles sont mes statistiques ?", "Wie sieht meine Statistik aus?", "¿Cuáles son mis estadísticas?"),
        "how did my last game go": ("Comment s'est passée ma dernière partie ?", "Wie lief mein letztes Spiel?", "¿Cómo fue mi última partida?"), "what weapons do i carry": ("Quelles armes je porte ?", "Welche Waffen trage ich?", "¿Qué armas llevo?"), "how full is my vault": ("Mon coffre est-il plein ?", "Wie voll ist mein Tresor?", "¿Cómo está de lleno mi depósito?"),
        "how much glimmer do i have": ("Combien de lumens ai-je ?", "Wie viel Glimmer habe ich?", "¿Cuántos lúmenes tengo?"), "what is at my postmaster": ("Qu'y a-t-il chez mon commis des postes ?", "Was liegt in meiner Poststelle?", "¿Qué hay en mi administración?"), "is trials of osiris on": ("Le Jugement d'Osiris est-il en cours ?", "Laufen gerade die Prüfungen von Osiris?", "¿Están en marcha las Pruebas de Osiris?"),
        "which raids have a challenge this week": ("Quels raids ont un défi cette semaine ?", "Welche Raids haben diese Woche eine Herausforderung?", "¿Qué incursiones tienen un desafío esta semana?")}
for en, three in SAME.items(): ok("understands: " + en, [understand(l, q) for l, q in zip(LANGS[1:], three)] == [en] * 3)
ok("reminders keep their own words", [understand(*x) for x in (("fr", "Rappelle-moi demain à 18h30 d'appeler Zoé"), ("de", "Erinnere mich in einer halben Stunde daran, Ana anzurufen"), ("es", "Recuérdame estirarme en 10 minutos"))] == ["remind me at 18:30 tomorrow to appeler Zoé", "remind me in 30 minutes to Ana anzurufen", "remind me in 10 minutes to estirarme"])
home = (("fr", "Éteins la lumière du salon"), ("de", "Schalte das Licht aus"), ("es", "Apaga la luz")); ok("home orders are left for Home Assistant", all(understand(l, q) == q for l, q in home))
ok("its own life is no legend", [understand(*x) for x in (("fr", "Raconte l'histoire de ta vie"), ("de", "Erzähl mir die Geschichte von dir"), ("es", "Cuéntame la historia de tu vida"))] == ["tell me something"] * 3)
now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc); d = Destiny(now=lambda: now)
for l, q, words in (("fr", SAME["is xur here"][0], ("Xûr est absent", "dans 1 jour et 5 heures", "demain")), ("de", SAME["is xur here"][1], ("Xûr ist nicht da", "in 1 Tag und 5 Stunden", "Uhr")), ("es", SAME["is xur here"][2], ("Xûr no está", "dentro de 1 día y 5 horas", "mañana"))):
    with use(l): a = d.answer(understand(l, q))
    print("    ", a); ok("answers in " + l, all(w in a for w in words))
c = {"reminders": [], "raid_nights": []}; k = Desk(c)
with use("fr"): a = k.answer(understand("fr", "rappelle-moi dans dix minutes de sortir le chien"), now); b = k.tick(now.replace(minute=11))
print("    ", a, b); ok("a French reminder, from start to end", "Je vous le rappellerai à" in a and b == ["Rappel, Gardien : sortir le chien."])
ok("which language is a text", [language(*x) for x in (("Dinner is ready, Guardian.", "fr"), ("Le dîner est prêt, Gardien.", "en"), ("Das Essen ist fertig", "en"), ("La cena está lista", "en"), ("Hello", "fr"), ("Xûr", "de"))] == ["en", "fr", "de", "es", "fr", "de"])
# the report
me = os.path.basename(os.path.expanduser("~")); journal.knows({"code": "s3cretcode", "bungie_name": "Zavala#1234", "bungie_pass": {"access": "abcdefgh123"}, "ha_url": "http://home.example:8123"})
dirty = "http://10.1.2.3:8750/?code=s3cretcode C:\\Users\\%s\\x /home/%s/y zavala#1234 abcdefgh123 http://home.example:8123/api a.b@c.de 02:00:5e:10:00:ff 10.1.2.3 10.9.9.9 fe80::1:2:3 127.0.0.1 at 20:31:05 version 0.18.0" % (me, me)
x = journal.clean(dirty); print("    ", x)
ok("nothing private stays", not any(w.lower() in x.lower() for w in ("s3cret", "zavala", "abcdefgh", "home.example", "a.b@c", "02:00:5e", "10.1.2.3", "10.9.9.9", "fe80", "Users\\" + me)))
ok("what helps stays", x.count("[address 1]") == 2 and all(w in x for w in ("[address 2]", "127.0.0.1", "20:31:05", "0.18.0")))
p = os.path.join(tempfile.mkdtemp(), "l.txt"); l = journal.Log(p); l.write("one 10.1.2.3\ntw"); l.write("o\n"); t = open(p).read(); ok("the log: time, whole lines, cleaned", len(t.splitlines()) == 2 and "[address 1]" in t and t.endswith("two\n"))
# The app (journal.VERSION) and the firmware (GHOST_VERSION) carry their own versions: the app may run ahead for a
# companion-only release, but it must never trail the firmware, or the self-update would offer a downgrade.
import updates
fw = re.search(r'GHOST_VERSION "([^"]+)"', open(os.path.join(H, "..", "firmware", "src", "ghost.h")).read())[1]
ok("the firmware version is a real version", bool(updates.parse(fw)))
ok("the app is not older than the firmware", not updates.newer(fw, journal.VERSION))
print("ALL %d PASS" % n)
