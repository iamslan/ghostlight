"""The Ghost's languages: what it says, and what it understands, in English, French, German and Spanish.

T("Hello, Guardian.") gives the sentence in the language of the moment: the one of the question (`with use("fr")`), or the owner's.
understand("fr", "Rappelle-moi dans dix minutes de sortir") gives the same question in English, for the parsers in the other files.
"""
import contextlib, re, threading, unicodedata
LANGS = ("en", "fr", "de", "es"); usual = {"lang": "en"}; _here = threading.local()
def now_in(): return getattr(_here, "lang", None) or usual["lang"]
@contextlib.contextmanager
def use(lang):
    before = getattr(_here, "lang", None); _here.lang = lang if lang in LANGS else None
    try: yield
    finally: _here.lang = before

# English | French | German | Spanish
LINES = """
You now wear {0}.|Vous portez maintenant {0}.|Du trägst jetzt {0}.|Ahora llevas {0}.
Your average goes from {0} to {1} power.|Votre moyenne passe de {0} à {1} de puissance.|Dein Durchschnitt steigt von {0} auf {1} Power.|Tu media pasa de {0} a {1} de poder.
I could not change the rest.|Je n'ai pas pu changer le reste.|Den Rest konnte ich nicht wechseln.|No pude cambiar el resto.
You already wear the strongest you have.|Vous portez déjà ce que vous avez de plus puissant.|Du trägst schon das Stärkste, was du hast.|Ya llevas lo más potente que tienes.
You don't have {0}.|Vous n'avez pas {0}.|Du hast {0} nicht.|No tienes {0}.
You have {0} of them.|Vous en avez {0}.|Du hast {0} davon.|Tienes {0}.
You are wearing {0} right now.|Vous portez {0} en ce moment.|Du trägst {0} gerade.|Ahora mismo llevas {0}.
You have {0} with you.|Vous avez {0} sur vous.|Du hast {0} dabei.|Llevas {0} contigo.
{0} is at the postmaster of your {1}.|{0} est chez le commis des postes de votre {1}.|{0} liegt bei der Poststelle deines {1}.|{0} está en la administración de correos de tu {1}.
Your {1} is wearing {0}. I can't take it from there.|Votre {1} porte {0}. Je ne peux pas l'y prendre.|Dein {1} trägt {0}. Von dort kann ich es nicht holen.|Tu {1} lleva {0}. No puedo cogerlo de ahí.
{0} cannot be moved.|{0} ne peut pas être déplacé.|{0} lässt sich nicht bewegen.|{0} no se puede mover.
{0} is in your vault, at {1} power.|{0} est dans votre coffre, à {1} de puissance.|{0} liegt in deinem Tresor, mit {1} Power.|{0} está en tu depósito, con {1} de poder.
Your {1} has {0}, at {2} power.|Votre {1} a {0}, à {2} de puissance.|Dein {1} hat {0}, mit {2} Power.|Tu {1} tiene {0}, con {2} de poder.
Shall I bring it?|Je vous l'apporte ?|Soll ich es dir bringen?|¿Te lo traigo?
I can't find it any more.|Je ne le trouve plus.|Ich finde es nicht mehr.|Ya no lo encuentro.
{0} is with you now.|{0} est sur vous.|{0} ist jetzt bei dir.|{0} ya está contigo.
Then it stays where it is.|Alors je n'y touche pas.|Dann bleibt es, wo es ist.|Entonces se queda donde está.
Bungie found no room for it.|Bungie n'a pas trouvé de place.|Bungie hat keinen Platz dafür gefunden.|Bungie no encontró sitio.
Your session lasted {0}.|Votre session a duré {0}.|Deine Sitzung dauerte {0}.|Tu sesión duró {0}.
Activities: {0}.|Activités : {0}.|Aktivitäten: {0}.|Actividades: {0}.
Crucible matches won: {0} of {1}.|Matchs de l'Épreuve gagnés : {0} sur {1}.|Gewonnene Schmelztiegel-Spiele: {0} von {1}.|Partidas del Crisol ganadas: {0} de {1}.
Next time: {0}.|La prochaine fois : {0}.|Nächstes Mal: {0}.|La próxima vez: {0}.
Your power starts at 10 again. That is normal: new gear drops at 300 or more, and the highest power is 550.|Votre puissance repart à 10. C'est normal : le nouvel équipement tombe à 300 ou plus, et le maximum est de 550.|Deine Power beginnt wieder bei 10. Das ist normal: Neue Ausrüstung kommt mit 300 oder mehr, und das Maximum ist 550.|Tu poder vuelve a empezar en 10. Es normal: el equipo nuevo sale con 300 o más, y el máximo es 550.
In the Tower, the Monument of Triumph in the middle starts a quest that shows you around.|À la Tour, le Monument du Triomphe, au centre, lance une quête qui vous remet dans le bain.|Im Turm startet das Monument des Triumphs in der Mitte eine Quest, die dir alles zeigt.|En la Torre, el Monumento del Triunfo, en el centro, inicia una misión que te lo enseña todo.
To find other players, use the Fireteam Finder on the roster screen.|Pour trouver d'autres joueurs, utilisez la recherche d'escouade, sur l'écran des amis.|Andere Spieler findest du mit der Einsatztrupp-Suche im Freunde-Bildschirm.|Para encontrar a otros jugadores, usa el buscador de escuadras en la pantalla de amigos.
Your old weapons and armor still work. New ones are stronger.|Vos anciennes armes et armures marchent toujours. Les nouvelles sont plus fortes.|Deine alten Waffen und Rüstungen funktionieren noch. Neue sind stärker.|Tus armas y armaduras antiguas siguen sirviendo. Las nuevas son más fuertes.
You have the highest Guardian Rank. The raids and dungeons are open to you.|Vous avez le rang de Gardien le plus haut. Les raids et les donjons vous attendent.|Du hast den höchsten Hüter-Rang. Die Raids und Dungeons stehen dir offen.|Tienes el rango de guardián más alto. Las incursiones y las mazmorras te esperan.
Every step to Guardian Rank {0} is done. Look at your Guardian Ranks in the game to claim it.|Toutes les étapes vers le rang {0} sont faites. Ouvrez vos rangs de Gardien dans le jeu pour le valider.|Alle Schritte zu Hüter-Rang {0} sind geschafft. Öffne im Spiel deine Hüter-Ränge, um ihn abzuholen.|Todos los pasos hacia el rango {0} están hechos. Abre tus rangos de guardián en el juego para reclamarlo.
Your next step is {0}|Votre prochaine étape : {0}|Dein nächster Schritt: {0}|Tu próximo paso: {0}
You are at {0} of {1}.|Vous en êtes à {0} sur {1}.|Du bist bei {0} von {1}.|Llevas {0} de {1}.
After that, {0} more to Guardian Rank {1}.|Ensuite, encore {0} avant le rang {1}.|Danach noch {0} bis Hüter-Rang {1}.|Después, {0} más hasta el rango {1}.
It is the last one to Guardian Rank {0}.|C'est la dernière avant le rang {0}.|Es ist der letzte bis Hüter-Rang {0}.|Es el último hasta el rango {0}.
You reached Guardian Rank {0}.|Vous avez atteint le rang de Gardien {0}.|Du hast Hüter-Rang {0} erreicht.|Has alcanzado el rango de guardián {0}.
Done: {0}.|C'est fait : {0}.|Geschafft: {0}.|Hecho: {0}.
{0} and {1}|{0} et {1}|{0} und {1}|{0} y {1}
in {0}|dans {0}|in {0}|dentro de {0}
today at {0}|aujourd'hui à {0}|heute um {0} Uhr|hoy a las {0}
tomorrow at {0}|demain à {0}|morgen um {0} Uhr|mañana a las {0}
on Monday at {0}|lundi à {0}|am Montag um {0} Uhr|el lunes a las {0}
on Tuesday at {0}|mardi à {0}|am Dienstag um {0} Uhr|el martes a las {0}
on Wednesday at {0}|mercredi à {0}|am Mittwoch um {0} Uhr|el miércoles a las {0}
on Thursday at {0}|jeudi à {0}|am Donnerstag um {0} Uhr|el jueves a las {0}
on Friday at {0}|vendredi à {0}|am Freitag um {0} Uhr|el viernes a las {0}
on Saturday at {0}|samedi à {0}|am Samstag um {0} Uhr|el sábado a las {0}
on Sunday at {0}|dimanche à {0}|am Sonntag um {0} Uhr|el domingo a las {0}
no time at all|aucun temps|überhaupt keine Zeit|nada de tiempo
I don't know that one yet. |Celle-là, je ne la connais pas encore. |Das weiß ich noch nicht. |Esa todavía no la sé. 
Ask me about your Guardian, your rank, your triumphs, your clan, your career, your vault or your loadouts. About Xûr, the raids and events of the week, or the legend of a weapon. I can also keep time: say, remind me in ten minutes.|Interrogez-moi sur votre Gardien, votre rang, vos triomphes, votre clan, votre carrière, votre coffre ou vos équipements. Sur Xûr, les raids et les événements de la semaine, ou la légende d'une arme. Je surveille aussi l'heure : dites, rappelle-moi dans dix minutes.|Frag mich nach deinem Hüter, deinem Rang, deinen Triumphen, deinem Clan, deiner Laufbahn, deinem Tresor oder deinen Loadouts. Nach Xûr, den Raids und Events der Woche oder der Legende einer Waffe. Ich achte auch auf die Zeit: Sag, erinnere mich in zehn Minuten.|Pregúntame por tu Guardián, tu rango, tus triunfos, tu clan, tu carrera, tu depósito o tus equipamientos. Por Xûr, las incursiones y los eventos de la semana, o la leyenda de un arma. También controlo el tiempo: di, recuérdame en diez minutos.
There is more to it, for another day.|Il y en a plus, pour un autre jour.|Es gibt noch mehr, für einen anderen Tag.|Hay más, para otro día.
You are Guardian Rank {0}, {1}.|Vous êtes Gardien de rang {0}, {1}.|Du hast den Hüterrang {0}, {1}.|Tienes el rango de Guardián {0}, {1}.
Your best ever is rank {0}.|Votre record est le rang {0}.|Dein bester war Rang {0}.|Tu mejor marca es el rango {0}.
Your triumph score is {0}, and {1} over your whole life.|Votre score de triomphes est de {0}, et de {1} sur toute votre vie.|Deine Triumphpunktzahl ist {0}, und {1} über dein ganzes Leben.|Tu puntuación de triunfos es {0}, y {1} en toda tu vida.
You are not in a clan. Your Ghost counts as one.|Vous n'avez pas de clan. Votre Spectre en vaut bien un.|Du bist in keinem Clan. Dein Geist zählt als einer.|No tienes clan. Tu Espectro cuenta como uno.
Your clan is {0}. {1} of its {2} members are online.|Votre clan est {0}. Membres en ligne : {1} sur {2}.|Dein Clan ist {0}. {1} von {2} Mitgliedern sind online.|Tu clan es {0}. Miembros en línea: {1} de {2}.
Your clan is {0}. Nobody of its {1} members is online.|Votre clan est {0}. Aucun de ses {1} membres n'est en ligne.|Dein Clan ist {0}. Keines der {1} Mitglieder ist online.|Tu clan es {0}. Ninguno de sus {1} miembros está en línea.
Raids finished: {0}. Dungeons finished: {1}.|Raids terminés : {0}. Donjons terminés : {1}.|Abgeschlossene Raids: {0}. Abgeschlossene Dungeons: {1}.|Incursiones completadas: {0}. Mazmorras completadas: {1}.
In the Crucible you won {0} of {1} matches, with {2} kills for every death.|Dans l'Épreuve, vous avez gagné {0} matchs sur {1}, avec {2} éliminations par mort.|Im Schmelztiegel hast du {0} von {1} Spielen gewonnen, mit {2} Kills pro Tod.|En el Crisol has ganado {0} de {1} partidas, con {2} bajas por muerte.
You have not been in the Crucible yet.|Vous n'avez pas encore mis les pieds dans l'Épreuve.|Du warst noch nicht im Schmelztiegel.|Todavía no has pisado el Crisol.
I have nothing to count yet.|Je n'ai encore rien à compter.|Ich habe noch nichts zu zählen.|Todavía no tengo nada que contar.
You have defeated {0} enemies and died {1} times. I brought you back every time.|Vous avez vaincu {0} ennemis et vous êtes mort {1} fois. Je vous ai ramené à chaque fois.|Du hast {0} Feinde besiegt und bist {1} Mal gestorben. Ich habe dich jedes Mal zurückgeholt.|Has derrotado a {0} enemigos y has muerto {1} veces. Te traje de vuelta todas ellas.
You do your best work with the {0}.|Votre arme de prédilection : {0}.|Am besten liegt dir diese Waffe: {0}.|Lo tuyo es esta arma: {0}.
auto rifle|fusil automatique|Automatikgewehr|fusil automático
trace rifle|fusil à rayon|Spurgewehr|fusil de rastreo
bow|arc|Bogen|arco
fusion rifle|fusil à fusion|Fusionsgewehr|fusil de fusión
glaive|glaive|Glefe|guja
grenade launcher|lance-grenades|Granatenwerfer|lanzagranadas
hand cannon|revolver|Handfeuerwaffe|cañón de mano
machine gun|mitrailleuse|Maschinengewehr|ametralladora
pulse rifle|fusil à impulsion|Impulsgewehr|fusil de pulsos
rocket launcher|lance-roquettes|Raketenwerfer|lanzacohetes
scout rifle|fusil d'éclaireur|Scoutgewehr|fusil de explorador
shotgun|fusil à pompe|Schrotflinte|escopeta
sidearm|pistolet|Pistole|pistola
sniper rifle|fusil de précision|Scharfschützengewehr|fusil de francotirador
submachine gun|pistolet-mitrailleur|Maschinenpistole|subfusil
sword|épée|Schwert|espada
Trials of Osiris|le Jugement d'Osiris|die Prüfungen von Osiris|las Pruebas de Osiris
Iron Banner|la Bannière de fer|das Eisenbanner|el Estandarte de Hierro
Yes, {0} is on.|Oui, c'est en cours : {0}.|Ja, das läuft gerade: {0}.|Sí, está en marcha: {0}.
I don't see {0} this week.|Je ne vois pas {0} cette semaine.|Ich sehe {0} diese Woche nicht.|No veo {0} esta semana.
{0} has begun, Guardian.|C'est commencé, Gardien : {0}.|Es hat begonnen, Hüter: {0}.|Ha empezado, Guardián: {0}.
This week there is a challenge in {0}.|Cette semaine, un défi vous attend dans {0}.|Diese Woche gibt es eine Herausforderung in {0}.|Esta semana hay un desafío en {0}.
I see no raid challenge this week.|Je ne vois pas de défi de raid cette semaine.|Ich sehe diese Woche keine Raid-Herausforderung.|No veo ningún desafío de incursión esta semana.
We are in {0}.|Nous sommes dans {0}.|Wir sind in {0}.|Estamos en {0}.
For that I need you to sign in with Bungie, on my page.|Pour cela, connectez-vous à Bungie, sur ma page.|Dafür musst du dich auf meiner Seite bei Bungie anmelden.|Para eso necesito que inicies sesión en Bungie, en mi página.
You have {0} glimmer and {1} bright dust.|Vous avez {0} lumens et {1} poussières brillantes.|Du hast {0} Glimmer und {1} Glanzstaub.|Tienes {0} lúmenes y {1} de polvo luminoso.
Your vault holds {0} of {1} items.|Votre coffre contient {0} objets sur {1}.|In deinem Tresor liegen {0} von {1} Gegenständen.|Tu depósito tiene {0} de {1} objetos.
In your fireteam: {0}.|Dans votre escouade : {0}.|In deinem Einsatztrupp: {0}.|En tu escuadra: {0}.
It's just you and me, Guardian.|Il n'y a que vous et moi, Gardien.|Nur du und ich, Hüter.|Solo tú y yo, Guardián.
No weekly reward is waiting for you.|Aucune récompense hebdomadaire ne vous attend.|Keine Wochenbelohnung wartet auf dich.|No te espera ninguna recompensa semanal.
Your postmaster holds {0}. There is room for twenty-one.|Votre commis des postes garde {0}. Il y a de la place pour vingt et un.|Deine Poststelle hat {0}. Platz ist für einundzwanzig.|Tu administración tiene {0}. Caben veintiuno.
Your postmaster has nothing for you.|Le commis des postes n'a rien pour vous.|Die Poststelle hat nichts für dich.|La administración no tiene nada para ti.
You carry {0}.|Vous portez {0}.|Du trägst {0}.|Llevas {0}.
I can't see what you carry.|Je ne vois pas ce que vous portez.|Ich kann nicht sehen, was du trägst.|No puedo ver lo que llevas.
I find no game of yours.|Je ne trouve aucune partie de vous.|Ich finde kein Spiel von dir.|No encuentro ninguna partida tuya.
We left early that time.|Nous sommes partis tôt, cette fois-là.|Da sind wir früh gegangen.|Esa vez nos fuimos pronto.
The AI does not accept my key.|L'IA n'accepte pas ma clé.|Die KI akzeptiert meinen Schlüssel nicht.|La IA no acepta mi clave.
Your AI account has no credit left.|Votre compte d'IA n'a plus de crédit.|Dein KI-Konto hat kein Guthaben mehr.|Tu cuenta de IA no tiene crédito.
I can't reach the AI right now.|Je n'arrive pas à joindre l'IA pour le moment.|Ich erreiche die KI gerade nicht.|Ahora mismo no puedo contactar con la IA.
I'd rather not answer that one, Guardian.|Je préfère ne pas répondre à celle-là, Gardien.|Darauf antworte ich lieber nicht, Hüter.|Prefiero no responder a eso, Guardián.
Bungie's answer made no sense to me.|Je n'ai rien compris à la réponse de Bungie.|Aus Bungies Antwort werde ich nicht schlau.|La respuesta de Bungie no tiene sentido para mí.
I can't reach Bungie right now.|Je n'arrive pas à joindre Bungie pour le moment.|Ich erreiche Bungie gerade nicht.|Ahora mismo no puedo contactar con Bungie.
Bungie is doing maintenance.|Bungie est en maintenance.|Bungie führt gerade Wartungsarbeiten durch.|Bungie está en mantenimiento.
Bungie does not accept the key.|Bungie n'accepte pas la clé.|Bungie akzeptiert den Schlüssel nicht.|Bungie no acepta la clave.
Bungie did not answer.|Bungie n'a pas répondu.|Bungie hat nicht geantwortet.|Bungie no respondió.
I need your Bungie name, with its number, in my settings.|Il me faut votre nom Bungie, avec son numéro, dans mes réglages.|Ich brauche deinen Bungie-Namen mit der Nummer in meinen Einstellungen.|Necesito tu nombre de Bungie, con su número, en mis ajustes.
I can't find a Guardian with that Bungie name.|Je ne trouve aucun Gardien avec ce nom Bungie.|Ich finde keinen Hüter mit diesem Bungie-Namen.|No encuentro ningún Guardián con ese nombre de Bungie.
Your Guardians are hidden by your privacy settings on bungie dot net.|Vos Gardiens sont masqués par vos réglages de confidentialité sur bungie point net.|Deine Hüter sind durch deine Privatsphäre-Einstellungen auf Bungie Punkt net verborgen.|Tus Guardianes están ocultos por tus ajustes de privacidad en bungie punto net.
Your game is hidden by your privacy settings on bungie dot net. Signing in also solves that.|Votre partie est masquée par vos réglages de confidentialité sur bungie point net. Vous connecter règle aussi le problème.|Dein Spiel ist durch deine Privatsphäre-Einstellungen auf Bungie Punkt net verborgen. Eine Anmeldung löst das auch.|Tu partida está oculta por tus ajustes de privacidad en bungie punto net. Iniciar sesión también lo soluciona.
I can't see your Guardians.|Je ne vois pas vos Gardiens.|Ich kann deine Hüter nicht sehen.|No puedo ver a tus Guardianes.
This week's Nightfall is {0}.|La Nuit noire de cette semaine : {0}.|Die Dämmerung dieser Woche ist {0}.|El Ocaso de esta semana es {0}.
I see no Nightfall this week.|Je ne vois pas de Nuit noire cette semaine.|Ich sehe diese Woche keine Dämmerung.|No veo ningún Ocaso esta semana.
The daily reset is {0}, {1}.|La réinitialisation quotidienne a lieu {0}, {1}.|Der tägliche Reset ist {0}, {1}.|El reinicio diario es {0}, {1}.
The weekly reset is {0}, {1}.|La réinitialisation hebdomadaire a lieu {0}, {1}.|Der Wochen-Reset ist {0}, {1}.|El reinicio semanal es {0}, {1}.
You have spent {0} as a Guardian. I counted every one.|Vous avez passé {0} dans la peau d'un Gardien. Je les ai toutes comptées.|Du warst {0} als Hüter unterwegs. Ich habe jede einzelne gezählt.|Has pasado {0} como Guardián. Las he contado todas.
Your {0} is at {1} power.|Votre {0} a une puissance de {1}.|Dein {0} hat Power {1}.|Tu {0} tiene {1} de poder.
It is {0}.|Il est {0}.|Es ist {0} Uhr.|Son las {0}.
I'm your Ghost. The old network went dark, so somebody gave me a new light.|Je suis votre Spectre. L'ancien réseau s'est éteint, alors quelqu'un m'a offert une nouvelle lumière.|Ich bin dein Geist. Das alte Netzwerk erlosch, also gab mir jemand ein neues Licht.|Soy tu Espectro. La antigua red se apagó, así que alguien me dio una nueva luz.
Hello, Guardian.|Bonjour, Gardien.|Hallo, Hüter.|Hola, Guardián.
I'm here, Guardian.|Je suis là, Gardien.|Ich bin hier, Hüter.|Aquí estoy, Guardián.
Guardian. Good to hear from you.|Gardien. Content d'avoir de vos nouvelles.|Hüter. Schön, von dir zu hören.|Guardián. Me alegra saber de ti.
Any time, Guardian.|À votre service, Gardien.|Jederzeit, Hüter.|Cuando quieras, Guardián.
That's what I'm here for.|Je suis là pour ça.|Dafür bin ich da.|Para eso estoy.
For that I need a Bungie key. You can add one in my settings.|Pour cela, il me faut une clé Bungie. Vous pouvez l'ajouter dans mes réglages.|Dafür brauche ich einen Bungie-Schlüssel. Du kannst ihn in meinen Einstellungen eintragen.|Para eso necesito una clave de Bungie. Puedes añadirla en mis ajustes.
Xûr is away. He arrives {0}, {1}.|Xûr est absent. Il arrive {0}, {1}.|Xûr ist nicht da. Er kommt {0}, {1}.|Xûr no está. Llega {0}, {1}.
Xûr is here. He leaves {0}, {1}.|Xûr est là. Il repart {0}, {1}.|Xûr ist da. Er geht {0}, {1}.|Xûr está aquí. Se va {0}, {1}.
He is selling {0}.|Il vend {0}.|Er verkauft {0}.|Vende {0}.
The weekly reset is here, Guardian. New challenges are waiting.|C'est la réinitialisation, Gardien. De nouveaux défis vous attendent.|Der Wochen-Reset ist da, Hüter. Neue Herausforderungen warten.|Ha llegado el reinicio semanal, Guardián. Te esperan nuevos desafíos.
Xûr has arrived, Guardian. He stays until Tuesday.|Xûr est arrivé, Gardien. Il reste jusqu'à mardi.|Xûr ist angekommen, Hüter. Er bleibt bis Dienstag.|Xûr ha llegado, Guardián. Se queda hasta el martes.
One hour until the weekly reset. Finish what you started, Guardian.|Plus qu'une heure avant la réinitialisation. Terminez ce que vous avez commencé, Gardien.|Noch eine Stunde bis zum Wochen-Reset. Bring zu Ende, was du begonnen hast, Hüter.|Falta una hora para el reinicio semanal. Termina lo que empezaste, Guardián.
{0} of focus. I'll keep watch, Guardian.|{0} de concentration. Je monte la garde, Gardien.|{0} Fokus. Ich halte Wache, Hüter.|{0} de concentración. Yo vigilo, Guardián.
Focus stopped.|Concentration arrêtée.|Fokus beendet.|Concentración detenida.
You were not focusing. I wasn't going to say anything.|Vous n'étiez pas en pleine concentration. Je n'allais rien dire.|Du warst gar nicht im Fokus. Ich wollte nichts sagen.|No te estabas concentrando. No iba a decir nada.
something, but you didn't say what|quelque chose, mais vous n'avez pas dit quoi|etwas, aber du hast nicht gesagt, was|algo, pero no dijiste qué
your timer is done|votre minuteur est terminé|dein Timer ist abgelaufen|tu temporizador ha terminado
That's fifty reminders. Finish one first.|Cela fait cinquante rappels. Terminez-en un d'abord.|Das sind fünfzig Erinnerungen. Erledige erst eine.|Ya son cincuenta recordatorios. Termina uno primero.
I'll remind you at {0}.|Je vous le rappellerai à {0}.|Ich erinnere dich um {0} Uhr.|Te lo recordaré a las {0}.
I'll remind you tomorrow at {0}.|Je vous le rappellerai demain à {0}.|Ich erinnere dich morgen um {0} Uhr.|Te lo recordaré mañana a las {0}.
All reminders forgotten.|Tous les rappels sont oubliés.|Alle Erinnerungen vergessen.|Todos los recordatorios olvidados.
You have no reminders.|Vous n'avez aucun rappel.|Du hast keine Erinnerungen.|No tienes recordatorios.
You have {0}: {1}.|Vous en avez {0} : {1}.|Du hast {0}: {1}.|Tienes {0}: {1}.
{0} at {1}|{0} à {1}|{0} um {1} Uhr|{0} a las {1}
That's no time at all, Guardian. Try: remind me in ten minutes to stretch.|Ça ne fait aucun temps, Gardien. Essayez : rappelle-moi dans dix minutes de m'étirer.|Das ist gar keine Zeit, Hüter. Versuch: Erinnere mich in zehn Minuten ans Dehnen.|Eso no es nada de tiempo, Guardián. Prueba: recuérdame en diez minutos estirarme.
I don't know that time.|Je ne connais pas cette heure.|Diese Uhrzeit kenne ich nicht.|No conozco esa hora.
When? Say for example: remind me in ten minutes to check the oven.|Quand ? Dites par exemple : rappelle-moi dans dix minutes de surveiller le four.|Wann? Sag zum Beispiel: Erinnere mich in zehn Minuten an den Ofen.|¿Cuándo? Di por ejemplo: recuérdame en diez minutos mirar el horno.
Break's over, Guardian. Ready when you are.|La pause est finie, Gardien. Je suis prêt quand vous l'êtes.|Die Pause ist vorbei, Hüter. Bereit, wenn du es bist.|Se acabó el descanso, Guardián. Cuando quieras.
{0} done. Good work. Take {1}, away from the screen.|{0} accomplies. Beau travail. Prenez {1}, loin de l'écran.|{0} geschafft. Gute Arbeit. Nimm dir {1}, weg vom Bildschirm.|{0} completados. Buen trabajo. Tómate {1}, lejos de la pantalla.
Guardian, {0}.|Gardien, {0}.|Hüter, {0}.|Guardián, {0}.
Reminder, Guardian: {0}.|Rappel, Gardien : {0}.|Erinnerung, Hüter: {0}.|Recordatorio, Guardián: {0}.
{name}. Six Guardians, one Ghost. Good luck.|{name}. Six Gardiens, un Spectre. Bonne chance.|{name}. Sechs Hüter, ein Geist. Viel Glück.|{name}. Seis Guardianes, un Espectro. Buena suerte.
{name}. Whatever is in there, it doesn't know you're coming.|{name}. Quoi qu'il y ait là-dedans, ça ne vous attend pas.|{name}. Was auch immer da drin ist, es ahnt nicht, dass du kommst.|{name}. Lo que haya ahí dentro no sabe que vienes.
{name}. Watch each other's backs.|{name}. Couvrez-vous les uns les autres.|{name}. Passt aufeinander auf.|{name}. Cubríos las espaldas.
{name}. I'll light the way. You handle the rest.|{name}. J'éclaire le chemin. Vous faites le reste.|{name}. Ich leuchte den Weg. Du machst den Rest.|{name}. Yo ilumino el camino. Tú encárgate del resto.
{name}. Show them what a Guardian can do.|{name}. Montrez-leur ce dont un Gardien est capable.|{name}. Zeig ihnen, was ein Hüter kann.|{name}. Enséñales de qué es capaz un Guardián.
{name}. Eyes open. They have Ghosts too.|{name}. Ouvrez l'œil. Eux aussi ont des Spectres.|{name}. Augen auf. Die haben auch Geister.|{name}. Ojos abiertos. Ellos también tienen Espectros.
{name}. I'm with you, Guardian.|{name}. Je suis avec vous, Gardien.|{name}. Ich bin bei dir, Hüter.|{name}. Estoy contigo, Guardián.
{name}. Let's get to work.|{name}. Au travail.|{name}. An die Arbeit.|{name}. Manos a la obra.
{name}. A quiet moment. Enjoy it.|{name}. Un moment de calme. Profitez-en.|{name}. Ein ruhiger Moment. Genieß ihn.|{name}. Un momento de calma. Disfrútalo.
We left before the end. It will still be there tomorrow. {0}.|Nous sommes partis avant la fin. Ce sera encore là demain. {0}.|Wir sind vor dem Ende gegangen. Morgen ist es auch noch da. {0}.|Nos fuimos antes del final. Mañana seguirá ahí. {0}.
Victory!|Victoire !|Sieg!|¡Victoria!
We'll get them next time.|On les aura la prochaine fois.|Nächstes Mal kriegen wir sie.|La próxima vez los venceremos.
Done.|C'est fait.|Geschafft.|Hecho.
{0} {1}, {2}, and not a single death. Impressive.|{0} {1}, {2}, et pas une seule mort. Impressionnant.|{0} {1}, {2} und kein einziger Tod. Beeindruckend.|{0} {1}, {2} y ni una sola muerte. Impresionante.
{0} {1}, {2}, {3}. You can't blame me for that one.|{0} {1}, {2}, {3}. Vous ne pouvez pas me la reprocher.|{0} {1}, {2}, {3}. Den kannst du mir nicht anhängen.|{0} {1}, {2}, {3}. De esa no me puedes culpar.
{0} {1}, {2}, {3}. We don't talk about the last one.|{0} {1}, {2}, {3}. On ne parle pas de la dernière.|{0} {1}, {2}, {3}. Über den letzten reden wir nicht.|{0} {1}, {2}, {3}. De la última no hablamos.
{0} {1}, {2}, {3}. My arms are tired, and I don't have arms.|{0} {1}, {2}, {3}. J'ai mal aux bras, et je n'ai pas de bras.|{0} {1}, {2}, {3}. Mir tun die Arme weh, dabei habe ich keine.|{0} {1}, {2}, {3}. Me duelen los brazos, y no tengo brazos.
Your postmaster holds {0}. At twenty-one it starts throwing things away.|Votre commis des postes garde {0}. À partir de vingt et un, il commence à jeter.|Deine Poststelle verwahrt {0}. Ab einundzwanzig wirft sie Sachen weg.|Tu administración de correos guarda {0}. Al llegar a veintiuno empieza a tirar cosas.
Xûr leaves {0}.|Xûr part {0}.|Xûr geht {0}.|Xûr se va {0}.
The weekly reset is {0}.|Réinitialisation hebdomadaire {0}.|Der wöchentliche Reset ist {0}.|El reinicio semanal es {0}.
You've been playing for more than {0}, Guardian. Take a break.|Vous jouez depuis plus de {0}, Gardien. Faites une pause.|Du spielst seit mehr als {0}, Hüter. Mach eine Pause.|Llevas más de {0} jugando, Guardián. Haz una pausa.
You haven't played your Titan in {0}.|Vous n'avez pas joué votre Titan depuis {0}.|Du hast deinen Titan seit {0} nicht gespielt.|No juegas con tu Titán desde hace {0}.
You haven't played your Hunter in {0}.|Vous n'avez pas joué votre Chasseur depuis {0}.|Du hast deinen Jäger seit {0} nicht gespielt.|No juegas con tu Cazador desde hace {0}.
You haven't played your Warlock in {0}.|Vous n'avez pas joué votre Arcaniste depuis {0}.|Du hast deinen Warlock seit {0} nicht gespielt.|No juegas con tu Hechicero desde hace {0}.
Your postmaster only has room for {0}.|Votre commis des postes n'a plus de place que pour {0}.|Deine Poststelle hat nur noch Platz für {0}.|En tu administración de correos aún caben {0}.
Your postmaster is full.|Votre commis des postes n'a plus de place.|Deine Poststelle ist voll.|Tu administración de correos está llena.
{0} in your last Crucible match.|{0} dans votre dernier match de l'Épreuve.|{0} in deinem letzten Schmelztiegel-Spiel.|{0} en tu última partida del Crisol.
Better than the one before.|Mieux que le précédent.|Besser als davor.|Mejor que la anterior.
You have {0} waiting at the Tower.|Vous avez {0} à récupérer à la Tour.|Im Turm liegen {0} für dich bereit.|Tienes {0} esperando en la Torre.
To change your loadout I need you to sign in with Bungie, on my page.|Pour changer d'équipement, connectez-vous d'abord à Bungie dans Ghostlight.|Um dein Loadout zu wechseln, melde dich zuerst in Ghostlight bei Bungie an.|Para cambiar tu equipamiento, primero inicia sesión con Bungie en Ghostlight.
number {0}|numéro {0}|Nummer {0}|número {0}
number {0}, {1}|numéro {0}, {1}|Nummer {0}, {1}|número {0}, {1}
I know these loadouts: {0}.|Je connais ces équipements : {0}.|Ich kenne diese Loadouts: {0}.|Conozco estos equipamientos: {0}.
You have no saved loadouts on this Guardian.|Ce Gardien n'a aucun équipement enregistré.|Dieser Hüter hat keine gespeicherten Loadouts.|Este Guardián no tiene equipamientos guardados.
Bungie won't let me do that here. It works in orbit, in the Tower, or before you start the game.|Bungie ne m'y autorise pas ici. Cela marche en orbite, à la Tour ou avant de lancer le jeu.|Hier lässt Bungie mich das nicht tun. Es geht im Orbit, im Turm oder vor dem Spielstart.|Bungie no me deja hacerlo aquí. Funciona en órbita, en la Torre o antes de abrir el juego.
That did not work.|Cela n'a pas marché.|Das hat nicht geklappt.|No ha funcionado.
Loadout {0} is on. Looking sharp.|Équipement {0} en place. La classe.|Loadout {0} ist angelegt. Steht dir gut.|Equipamiento {0} puesto. Te queda genial.
Loadout {0}, {1}, is on. Looking sharp.|Équipement {0}, {1}, en place. La classe.|Loadout {0}, {1}, ist angelegt. Steht dir gut.|Equipamiento {0}, {1}, puesto. Te queda genial.
a friend|un ami|jemand|un amigo
To see your friends I need you to sign in with Bungie, on my page.|Pour voir vos amis, connectez-vous d'abord à Bungie dans Ghostlight.|Um deine Freunde zu sehen, melde dich zuerst in Ghostlight bei Bungie an.|Para ver a tus amigos, primero inicia sesión con Bungie en Ghostlight.
Nobody is online. Just you and me, Guardian.|Personne n'est en ligne. Juste vous et moi, Gardien.|Niemand ist online. Nur du und ich, Hüter.|No hay nadie en línea. Solo tú y yo, Guardián.
1 friend is online: {0}.|1 ami est en ligne : {0}.|1 Freund ist online: {0}.|1 amigo está en línea: {0}.
{1} friends are online: {0}.|{1} amis sont en ligne : {0}.|{1} Freunde sind online: {0}.|{1} amigos están en línea: {0}.
We're in orbit.|Nous sommes en orbite.|Wir sind im Orbit.|Estamos en órbita.
We're in {0}.|Nous sommes ici : {0}.|Wir sind hier: {0}.|Estamos en {0}.
I don't see you in the game right now.|Je ne vous vois pas dans le jeu en ce moment.|Ich sehe dich gerade nicht im Spiel.|Ahora mismo no te veo en el juego.
Raid night, Guardian. We leave in thirty minutes.|Soirée raid, Gardien. Départ dans trente minutes.|Raid-Abend, Hüter. In dreißig Minuten geht es los.|Noche de incursión, Guardián. Salimos en treinta minutos.
It's time. The raid is waiting.|C'est l'heure. Le raid nous attend.|Es ist so weit. Der Raid wartet.|Es la hora. La incursión nos espera.
{0} is already online.|{0} est déjà en ligne.|{0} ist schon online.|{0} ya está en línea.
{0} are already online.|{0} sont déjà en ligne.|{0} sind schon online.|{0} ya están en línea.
Incoming! {0} is raiding with 1 Guardian.|Ils arrivent ! {0} débarque avec 1 Gardien.|Achtung! {0} raidet uns mit 1 Hüter.|¡Atención! {0} llega con 1 Guardián.
Incoming! {0} is raiding with {1} Guardians.|Ils arrivent ! {0} débarque avec {1} Gardiens.|Achtung! {0} raidet uns mit {1} Hütern.|¡Atención! {0} llega con {1} Guardianes.
{0} just joined the fireteam. Welcome, Guardian.|{0} rejoint l'escouade. Bienvenue, Gardien.|{0} ist jetzt im Einsatztrupp. Willkommen, Hüter.|{0} se une a la escuadra. Te damos la bienvenida, Guardián.
{0} is back. The Light is strong with this one.|{0} est de retour. La Lumière est forte en ce Gardien.|{0} ist zurück. Das Licht ist stark in diesem Hüter.|{0} ha vuelto. La Luz es intensa en este Guardián.
{0} is back for month {1}. The Light is strong with this one.|{0} est de retour pour le mois {1}. La Lumière est forte en ce Gardien.|{0} ist im Monat {1} wieder dabei. Das Licht ist stark in diesem Hüter.|{0} vuelve por el mes {1}. La Luz es intensa en este Guardián.
{0} brought 1 gift for the fireteam!|{0} apporte 1 cadeau à l'escouade !|{0} bringt 1 Geschenk für den Einsatztrupp!|¡{0} trae 1 regalo para la escuadra!
{0} brought {1} gifts for the fireteam!|{0} apporte {1} cadeaux à l'escouade !|{0} bringt {1} Geschenke für den Einsatztrupp!|¡{0} trae {1} regalos para la escuadra!
{0} gave {1} a subscription. Generous.|{0} offre un abonnement à {1}. Quelle générosité.|{0} schenkt {1} ein Abo. Großzügig.|{0} le regala una suscripción a {1}. Qué generosidad.
{0} sent 1 bit. Thank you, Guardian.|{0} envoie 1 bit. Merci, Gardien.|{0} schickt 1 Bit. Danke, Hüter.|{0} envía 1 bit. Gracias, Guardián.
{0} sent {1} bits. Thank you, Guardian.|{0} envoie {1} bits. Merci, Gardien.|{0} schickt {1} Bits. Danke, Hüter.|{0} envía {1} bits. Gracias, Guardián.
{0} says: {1}|{0} dit : {1}|{0} sagt: {1}|{0} dice: {1}
a link|un lien|ein Link|un enlace
Somebody|Quelqu'un|Jemand|Alguien
Home Assistant does not accept my key.|Home Assistant n'accepte pas ma clé.|Home Assistant akzeptiert meinen Schlüssel nicht.|Home Assistant no acepta mi clave.
Home Assistant did not understand me.|Home Assistant ne m'a pas compris.|Home Assistant hat mich nicht verstanden.|Home Assistant no me ha entendido.
I can't reach Home Assistant right now.|Je n'arrive pas à joindre Home Assistant pour le moment.|Ich erreiche Home Assistant gerade nicht.|Ahora mismo no puedo contactar con Home Assistant.
I have no answer to that.|Je n'ai pas de réponse à cela.|Darauf habe ich keine Antwort.|No tengo respuesta para eso.
I'm listening to {0} now, Guardian. I'll tell you when it needs you.|J'écoute {0} maintenant, Gardien. Je vous préviendrai quand il aura besoin de vous.|Ich höre jetzt {0} zu, Hüter. Ich sage dir, wenn du gebraucht wirst.|Ahora escucho a {0}, Guardián. Te avisaré cuando te necesite.
Titan|Titan|Titan|Titán
Hunter|Chasseur|Jäger|Cazador
Warlock|Arcaniste|Warlock|Hechicero
Guardian|Gardien|Hüter|Guardián
"""
ALL = {}
for _l in LINES.strip("\n").split("\n"): _p = _l.split("|"); ALL[_p[0]] = dict(zip(LANGS, _p))
def T(text, *a, **k):
    s = ALL.get(text, {}).get(now_in(), text); return s.format(*a, **k) if a or k else s
def every(text): return set(ALL[text].values())
def cap(s): return s[:1].upper() + s[1:]
UNITS = {"day": ("jour jours", "Tag Tagen", "día días"), "hour": ("heure heures", "Stunde Stunden", "hora horas"), "minute": ("minute minutes", "Minute Minuten", "minuto minutos"), "second": ("seconde secondes", "Sekunde Sekunden", "segundo segundos"),
         "kill": ("élimination éliminations", "Kill Kills", "baja bajas"), "death": ("mort morts", "Tod Tode", "muerte muertes"), "item": ("objet objets", "Gegenstand Gegenstände", "objeto objetos"),
         "weekly reward": ("récompense_hebdomadaire récompenses_hebdomadaires", "Wochenbelohnung Wochenbelohnungen", "recompensa_semanal recompensas_semanales")}
def plural(n, word):
    l = now_in()
    if l == "en": return "%d %s%s" % (n, word, "" if n == 1 else "s")
    return "%d %s" % (n, UNITS[word][LANGS.index(l) - 1].split()[0 if n == 1 or n == 0 and l == "fr" else 1].replace("_", " "))
def spoken_list(names): return names[0] if len(names) == 1 else T("{0} and {1}", ", ".join(names[:-1]), names[-1])

# ---- which language is this text? ----
WORDS = {"en": "the is are and you your with for not this that have has will was what when it's i'm please ready done", "fr": "le la les est une vous dans pour avec sur je bonjour heure et du au aux ce cette votre il pas que qui prêt",
         "de": "der die das ist und nicht ein eine du dein mit für auf ich bitte wir sind zu im hat fertig wann", "es": "el los las una con para por tu está es y que del al aquí gracias listo hola su está"}
MARKS = {"fr": "çœèêùâîûëï", "de": "ßäö", "es": "ñ¿¡áíó"}
def language(text, usually=None):
    usually = usually or "en"; t = re.sub(r"[Xx]ûr", "", text).lower(); w = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", t.replace("’", "'"))
    score = {l: sum(x in s.split() or l == "fr" and x[:2] in ("l'", "d'", "j'", "c'", "m'", "n'", "s'") for x in w) + 2 * any(c in t for c in MARKS.get(l, "")) for l, s in WORDS.items()}
    best = max(LANGS, key=lambda l: (score[l], l == usually))
    return best if score[best] >= (1 if best == "en" else 2) and score[best] > score[usually] else usually

# ---- understanding ----
def fold(s):
    """Small letters without accents, exactly as long as before, so that places in it are places in the original."""
    return "".join((unicodedata.normalize("NFD", c.lower()) or c)[0] for c in s.replace("’", "'").replace("ß", "s"))
def _numbers(s): return {w: int(n) for w, n in (x.split("=") for x in s.replace("_", " ").split(","))}
NUM = {"fr": _numbers("un=1,une=1,deux=2,trois=3,quatre=4,cinq=5,six=6,sept=7,huit=8,neuf=9,dix=10,onze=11,douze=12,quinze=15,vingt=20,vingt-cinq=25,vingt_cinq=25,trente=30,quarante=40,quarante-cinq=45,quarante_cinq=45,cinquante=50"),
       "de": _numbers("ein=1,eine=1,einer=1,einem=1,zwei=2,drei=3,vier=4,funf=5,sechs=6,sieben=7,acht=8,neun=9,zehn=10,elf=11,zwolf=12,funfzehn=15,zwanzig=20,funfundzwanzig=25,dreissig=30,dreisig=30,vierzig=40,funfundvierzig=45,funfzig=50"),
       "es": _numbers("un=1,una=1,uno=1,dos=2,tres=3,cuatro=4,cinco=5,seis=6,siete=7,ocho=8,nueve=9,diez=10,once=11,doce=12,quince=15,veinte=20,veinticinco=25,treinta=30,cuarenta=40,cuarenta_y_cinco=45,cincuenta=50")}
def _n(l): return r"(?:\d{1,4}|" + "|".join(sorted(map(re.escape, NUM[l]), key=len, reverse=True)) + ")"
def _span(l):
    """A length of time: 10 minutes, half an hour, an hour and a half, 1h30"""
    half, hour, minute, plus, and_half = {"fr": (r"(?:une |1 )?demi[- ]heure", r"(?:heures?|h)", r"(?:minutes?|mins?|mn)", "(?:et )?", "et demie?"),
        "de": (r"(?:einer |eine )?halben? stunde", r"(?:stunden?|std|h)", r"(?:minuten?|min)", "(?:und )?", "und eine halbe"), "es": (r"media hora", r"(?:horas?|h)", r"(?:minutos?|min)", "(?:y )?", "y media")}[l]; n = _n(l)
    return r"(?:(?P<half>\b%s\b)|\b(?P<h>%s) ?%s(?:\b|(?=\d))(?: ?(?:(?P<more>%s)|%s(?P<hm>%s)(?: ?%s)?)\b)?|\b(?P<m>%s) ?%s\b)" % (half, n, hour, and_half, plus, n, minute, n, minute)
SPAN = {l: _span(l) for l in NUM}
def _minutes(l, m):
    v = lambda s: 0 if not s else int(s) if s.isdigit() else NUM[l][s]
    return 30 if m["half"] else v(m["h"]) * 60 + (30 if m["more"] else v(m["hm"])) if m["h"] else v(m["m"])
REMIND = {"fr": r"^\s*(?:s'il (?:te|vous) plait,? )?(?:rappelle[rz]?[- ]moi|fais[- ]moi penser|(?:mets|lance|regle)[sz]?(?: moi)? un (?:minuteur|rappel|timer))\b", "de": r"^\s*(?:bitte )?(?:erinner[en]? mich|(?:stelle?|starte) (?:mir )?(?:einen |den )?(?:timer|wecker))\b(?: bitte\b)?",
          "es": r"^\s*(?:por favor,? )?(?:recuerdame|acuerdame|avisame|pon(?:me)? un (?:temporizador|recordatorio))\b"}
WITHIN = {"fr": "(?:dans|pour|de|pendant)", "de": "(?:in|auf|fur)", "es": "(?:en|dentro de|de|durante)"}
AT = {"fr": r"\ba (?P<h>\d{1,2}) ?(?:h|:|heures?)? ?(?P<mi>\d{2})?\b", "de": r"\bum (?P<h>\d{1,2})(?:[:.](?P<mi>\d{2}))?(?: uhr(?: (?P<mj>\d{2}))?)?\b", "es": r"\ba las? (?P<h>\d{1,2})(?:[:.](?P<mi>\d{2}))?\b"}
TOMORROW = {"fr": r"\bdemain\b", "de": r"\bmorgen\b", "es": r"(?<!la )\bmanana\b"}
LEAD = {"fr": r"^[\s,:]*(?:de |d'|que |qu'|a |pour )?", "de": r"^[\s,:]*(?:daran,? )?(?:dass |ans |an |zu )?", "es": r"^[\s,:]*(?:de que |que |de |a )?"}
# an order to a device in the home: never one of ours
HOME = {"fr": r"^(?:allume|eteins?|ouvre|ferme|reinitialise|redemarre|regle|baisse|monte|verrouille)\w* (?:le|la|les|l'|mon|ma|mes)\b", "de": r"^(?:schalte?|mache?|offne|schlies\w*|dimme|stelle?|starte|fahre?) (?:das|die|den|dem|mein\w*)\b(?!.*(?:timer|wecker))",
        "es": r"^(?:enciende|apaga|abre|cierra|reinicia|sube|baja|bloquea)\w* (?:el|la|los|las|mi|mis)\b"}
# "the legend of Thorn": the name of the thing stays as it was said
LEGEND = {"fr": r"\b(?:(?P<sure>(?:histoire|legende|lore)) (?:de |d'|du |des |derriere )|parle[sz]?[- ]moi (?:de |d'|du |des )|que sais[- ]tu (?:de |d'|du |des ))(?P<x>.+)", "de": r"\b(?:(?P<sure>(?:geschichte|legende|lore)) (?:von |vom |der |des |uber |hinter )|(?:erzahl\w*|sag) mir (?:etwas |was )?(?:von |vom |uber )|was weis{1,2}t du uber )(?P<x>.+)",
          "es": r"\b(?:(?P<sure>(?:historia|leyenda|lore)) (?:de |del |detras de )|habla(?:me)? (?:de |del |sobre )|que sabes (?:de |del |sobre ))(?P<x>.+)"}
OURS = {"fr": r"^(?:ta|ton|tes|toi|votre|vos|vous|ma|mon|mes|moi|un|une|ca)\b", "de": r"^(?:dein\w*|dir|dich|mein\w*|mir|mich|ein\w*|das$)\b", "es": r"^(?:tu|tus|ti|su|mi|mis|un|una|eso)\b"}
# "where is my Thorn", "bring me my Thorn": here too the name stays as it was said, unless it is a word of another question
FIND = {"fr": r"\b(?:ou (?:est|sont|se trouven?t?|ai[- ]je mis|j'ai mis)) (?:(?:mon|ma|mes|le|la|les) |l')(?P<x>.+)", "de": r"\bwo (?:ist|sind|liegt|liegen|hab\w* ich) (?:mein\w* |das |die |der )(?P<x>.+)", "es": r"\bdonde (?:esta|estan|tengo|deje|puse) (?:mis?|el|la|los|las) (?P<x>.+)"}
BRING = {"fr": r"\b(?:apporte|ramene|donne|passe|envoie|transfere|sors)(?:[rz]|nt)?(?:[- ]moi)? (?:mon|ma|mes) (?P<x>.+)", "de": r"\b(?:bring|hol|gib|schick)\w*(?: mir)? mein\w* (?P<x>.+)", "es": r"\b(?:trae|dame|pasa|envia)\w*(?: me)? mis? (?P<x>.+)"}
STRONG = {"fr": r"\b(?:equipe\w*|mets|mettre|enfile|porte\w*)\b.*\b(?:plus (?:puissant|fort)\w*|meilleure?s?|au mieux)\b", "de": r"\b(?:lege?|ruste?|ziehe?|trage?|nimm|anlegen|ausrusten)\b.*\b(?:starkst\w*|best\w*)\b|\b(?:starkst\w*|best\w*)\b.*\b(?:anlegen|ausrusten|anziehen)\b", "es": r"\b(?:equipa\w*|pon\w*|lleva\w*)\b.*\b(?:mas (?:potente|poderos|fuerte)\w*|mejor\w*)\b"}
GUNS, ARMOR = r"\b(?:armes?|waffen?|armas?)\b", r"\b(?:armures?|rustung\w*|armaduras?)\b"
KEEP = r"\b(?:gard\w*|behalt\w*|manten\w*|conserva\w*|guarda\w*)\b.*\bexoti\w*|\bexoti\w*\b.*\b(?:behalten|garder|mantener)\b"
NEW = {"fr": ((r"\b(?:ma|notre|la) (?:soiree|session)\b(?! raid)|\bbilan\b", "how was my session"), (r"\b(?:que|quoi|qu'est-ce que) (?:dois|doit|devrais|puis)[- ]?(?:je|on) (?:faire|jouer)\b|\bon (?:fait|joue) (?:a )?quoi\b|\b(?:je suis|suis) (?:\w+ )?perdue?\b|\bpar ou (?:je )?commenc\w*|\bguide[- ]moi\b|\bprochaine etape\b|\bje fais quoi\b", "what should i do next"),
              (r"\bqu'?est[- ]ce qui a change\b|\bqu'?a change\b|\bquoi de neuf\b", "what changed"), (r"\b(?:mon|de|quel) rang\b|\brang de gardien\b", "what is my guardian rank"), (r"\btriomphes?\b", "what is my triumph score"), (r"\bclan\b", "how is my clan"), (r"\bcombien\b.*\b(?:raids?|donjons?)\b", "how many raids have i finished"),
              (r"\b(?:ma|notre|la) derniere? (?:partie|activite|mission)\b|\bdernier (?:match|raid|assaut)\b", "how did my last game go"), (r"\b(?:epreuve|pvp)\b(?!s)(?!.*osiris)", "my crucible record"), (r"\bcarriere\b|\bstat(?:istique)?s\b|\bcombien\b.*\b(?:ennemis|tue\w*|mort\w*|eliminations)\b|\barme (?:preferee|favorite)\b", "what are my career stats"),
              (r"\bosiris\b", "is trials of osiris on"), (r"\bbanniere de fer\b|\biron banner\b", "is iron banner on"), (r"\b(?:quels?|defis?)\b.*\b(?:raids?|donjons?)\b|\b(?:raids?|defis?)\b.*\bsemaine\b", "which raids have a challenge this week"), (r"\bsaison\b|\bextension\b", "what season is it"),
              (r"\bcommis\b|\bobjets perdus\b", "what is at my postmaster"), (r"\brecompenses?\b", "any weekly rewards waiting for me"), (r"\bcoffre\b(?!.*\bverre\b)", "how full is my vault"), (r"\blumens?\b|\bpoussieres? brillantes?\b", "how much glimmer do i have"), (r"\bescouade\b", "who is in my fireteam"),
              (r"\b(?:quelles?|mes)\b.*\barmes\b", "what weapons do i carry")),
       "de": ((r"\bmein\w* (?:abend|sitzung|session)\b|\bbilanz\b", "how was my session"), (r"\bwas (?:soll(?:en|te)?|muss|machen|spielen) (?:ich|wir)\b.*|\bwo (?:fange|soll|beginne) ich\b.*|\bich bin (?:\w+ )?verloren\b|\bfuhr(?:e)? mich\b|\bnachster? schritt\b", "what should i do next"),
              (r"\bwas (?:hat sich geandert|ist neu|ist anders)\b", "what changed"), (r"\b(?:huter-?rang|mein rang|welchen rang)\b", "what is my guardian rank"), (r"\btriumph\w*\b", "what is my triumph score"), (r"\bclan\b", "how is my clan"), (r"\bwie ?viele\b.*\b(?:raids?|dungeons?)\b", "how many raids have i finished"),
              (r"\bletzte[ns]? (?:spiel|runde|match|aktivitat|mission|raid|strike)\b", "how did my last game go"), (r"\b(?:schmelztiegel\w*|pvp)\b", "my crucible record"), (r"\blaufbahn\b|\bkarriere\b|\bstatistik\w*\b|\bwie ?(?:viele|oft)\b.*\b(?:feinde|gegner|kills|gestorben)\b|\blieblingswaffe\b", "what are my career stats"),
              (r"\bosiris\b|\btrials\b", "is trials of osiris on"), (r"\beisenbanner\b|\biron banner\b", "is iron banner on"), (r"\b(?:welche\w*|herausforderung\w*)\b.*\b(?:raids?|dungeons?)\b|\braids?\b.*\bwoche\b", "which raids have a challenge this week"), (r"\bsaison\b|\bseason\b|\berweiterung\b", "what season is it"),
              (r"\bpoststelle\b|\bpostmeister\w*\b", "what is at my postmaster"), (r"\b(?:wochen)?belohnung\w*\b", "any weekly rewards waiting for me"), (r"\btresor\b", "how full is my vault"), (r"\bglimmer\b|\bglanzstaub\b", "how much glimmer do i have"), (r"\beinsatztrupp\b", "who is in my fireteam"),
              (r"\b(?:welche|meine)\b.*\bwaffen\b", "what weapons do i carry")),
       "es": ((r"\b(?:mi|nuestra) (?:noche|sesion|tarde)\b|\bresumen\b", "how was my session"), (r"\bque (?:debo|deberia|tengo que|hago|hacemos|jugamos)\b|\bpor donde empiezo\b|\bestoy (?:\w+ )?perdid[oa]\b|\bguiame\b|\bproximo paso\b", "what should i do next"),
              (r"\bque (?:ha cambiado|cambio|hay de nuevo)\b", "what changed"), (r"\b(?:mi|de|que) rango\b|\brango de guardian\b", "what is my guardian rank"), (r"\btriunfos?\b", "what is my triumph score"), (r"\bclan\b", "how is my clan"), (r"\bcuant[oa]s\b.*\b(?:raids?|incursion\w*|mazmorras?)\b", "how many raids have i finished"),
              (r"\bultim[oa] (?:partida|actividad|mision|incursion|raid|asalto)\b", "how did my last game go"), (r"\b(?:crisol|pvp)\b", "my crucible record"), (r"\bcarrera\b|\bestadisticas\b|\bcuant[oa]s\b.*\b(?:enemigos|bajas|veces|muert\w*)\b|\barma (?:preferida|favorita)\b", "what are my career stats"),
              (r"\bosiris\b", "is trials of osiris on"), (r"\bestandarte de hierro\b|\biron banner\b", "is iron banner on"), (r"\b(?:que|cuales|desafios?)\b.*\b(?:raids?|incursion\w*|mazmorras?)\b|\bincursion\w*\b.*\bsemana\b", "which raids have a challenge this week"), (r"\btemporada\b|\bexpansion\b", "what season is it"),
              (r"\badministracion\b|\bobjetos perdidos\b", "what is at my postmaster"), (r"\brecompensas?\b", "any weekly rewards waiting for me"), (r"\bdeposito\b", "how full is my vault"), (r"\blumen(?:es)?\b|\bpolvo luminoso\b", "how much glimmer do i have"), (r"\bescuadra\b", "who is in my fireteam"),
              (r"\b(?:que|mis)\b.*\barmas\b", "what weapons do i carry"))}
RULES = {"fr": ((r"\b(?:raconte\w*|blague|histoire)\b", "tell me something"), (r"\b(?:arret\w*|stop\w*|termin\w*|annul\w*|fini\w*)\b.*\b(?:concentration|focus|minuteur|pomodoro)", "stop focus"), (r"\b(?:concentr\w*|focus|pomodoro)\b", "focus"), (r"\b(?:oubli\w*|effac\w*|supprim\w*|annul\w*)\b.*\brappels?\b", "forget my reminders"),
                (r"\b(?:quels?|liste|mes|montre\w*)\b.*\brappels\b", "what are my reminders"), (r"\bxur\b.*\b(?:vend\w*|vente|propose|apporte|stock)|\b(?:vend\w*|apporte|propose|stock)\b.*\bxur\b", "what does xur sell"), (r"\bxur\b", "is xur here"), (r"\bnuit noire|\bnightfall\b|\bassauts?\b", "what is the nightfall"),
                (r"(?=.*\b(?:reinit\w*|reset))(?=.*\b(?:quotidien\w*|journalier\w*|du jour)\b)", "when is the daily reset"), (r"\breinit\w*|\breset\b|\bhebdomadaire\b", "when is the weekly reset"), (r"\bcombien\b.*\b(?:joue|heures|temps)\b|\btemps de jeu\b", "how many hours have i played"),
                (r"\bpuissance\b|\bniveau de lumiere\b|\bmon (?:gardien|personnage|titan|chasseur|arcaniste)\b", "what is my power level"), (r"\bqui\b.*\b(?:en ligne|joue|connecte\w*)\b|\bamis\b", "who is online"), (r"\bou (?:suis[- ]je|sommes[- ]nous|on est|je suis|est[- ]on)\b|\ba quoi\b.*\bjoue", "where am i"),
                (r"\b(?:equipements?|loadouts?)\b", "loadout"), (r"\bquelle heure\b", "what time is it"), (r"\bqui (?:es[- ]tu|etes[- ]vous|tu es)\b|\bton nom\b|\bt'appelles\b", "who are you"), (r"^\W*(?:bonjour|salut|bonsoir|coucou|bonne nuit|hello|hey)\b(?:\W+\w+){0,2}\W*$", "hello"), (r"\bmerci\b", "thank you"), (r"\baide\b|\bque (?:sais|peux)[- ]tu\b|\btu (?:sais|peux) faire\b|\b(?:savez|pouvez)[- ]vous faire\b", "help")),
         "de": ((r"\berzahl\w*\b|\bwitz\b|\bgeschichte\b", "tell me something"), (r"\b(?:stop\w*|beend\w*|abbrech\w*|brich)\b.*\b(?:fokus|konzentration|timer|pomodoro)|\b(?:fokus|konzentration|timer)\b.*\b(?:stop\w*|beenden|aus|abbrechen)\b", "stop focus"), (r"\b(?:fokus\w*|konzentr\w*|focus|pomodoro)\b", "focus"), (r"\b(?:vergiss|losch\w*|entfern\w*)\b.*\berinnerung(?:en)?\b", "forget my reminders"),
                (r"\b(?:welche|was|liste|zeig\w*|meine)\b.*\berinnerungen\b", "what are my reminders"), (r"\bxur\b.*\b(?:verkauf\w*|angebot|dabei|bringt|hat)\b|\b(?:verkauf\w*|bringt|hat)\b.*\bxur\b", "what does xur sell"), (r"\bxur\b", "is xur here"), (r"\bdammerung\w*|\bnightfall\b|\bstrikes?\b", "what is the nightfall"),
                (r"(?=.*\breset)(?=.*\b(?:taglich\w*|tages\w*|daily)\b)|\btages-?reset\b", "when is the daily reset"), (r"\b(?:wochen\w*[- ]?)?reset\b", "when is the weekly reset"), (r"\bwie (?:lange|viele? stunden)\b.*\bgespielt\b|\bspielzeit\b", "how many hours have i played"),
                (r"\bpower\b|\blichtlevel\b|\bmein(?:en)? (?:huter|charakter|titan|jager|warlock)\b", "what is my power level"), (r"\bwer\b.*\b(?:online|spielt|da)\b|\bfreunde\b", "who is online"), (r"\bwo (?:bin ich|sind wir)\b|\bwas spiele? ich\b", "where am i"),
                (r"\b(?:ausrustung\w*|loadouts?)\b", "loadout"), (r"\bwie spat\b|\bwieviel uhr\b|\bwie viel uhr\b", "what time is it"), (r"\bwer bist du\b|\bdein name\b|\bwie heist du\b|\bwie heisst du\b", "who are you"), (r"^\W*(?:hallo|hi|hey|moin|servus|guten (?:morgen|tag|abend)|gute nacht)\b(?:\W+\w+){0,2}\W*$", "hello"), (r"\bdanke\b", "thank you"), (r"\bhilfe\b|\bwas kannst du\b", "help")),
         "es": ((r"\bcuenta(?:me)?\b|\bchiste\b|\bhistoria\b", "tell me something"), (r"\b(?:par[ae]\w*|det[ei]\w*|termina\w*|cancela\w*)\b.*\b(?:concentracion|foco|temporizador|pomodoro)", "stop focus"), (r"\b(?:concentra\w*|enfoque|foco|pomodoro)\b", "focus"), (r"\b(?:olvida\w*|borra\w*|elimina\w*|cancela\w*)\b.*\brecordatorios?\b", "forget my reminders"),
                (r"\b(?:cuales|que|lista|mis|muestra\w*)\b.*\brecordatorios\b", "what are my reminders"), (r"\bxur\b.*\b(?:vende\w*|venta|trae|ofrece)\b|\b(?:vende\w*|trae|ofrece)\b.*\bxur\b", "what does xur sell"), (r"\bxur\b", "is xur here"), (r"\bocaso\b|\bnightfall\b|\basaltos?\b", "what is the nightfall"),
                (r"(?=.*\b(?:reinicio|reset))(?=.*\b(?:diario|dia)\b)", "when is the daily reset"), (r"\breinicio\b|\breset\b|\bsemanal\b", "when is the weekly reset"), (r"\bcuant[oa]s? (?:horas|tiempo)\b.*\bjuga\w*|\btiempo de juego\b", "how many hours have i played"),
                (r"\bpoder\b|\bnivel de luz\b|\bmi (?:guardian|personaje|titan|cazador|hechicero)\b", "what is my power level"), (r"\bquien\w*\b.*\b(?:en linea|jugando|juega|conectad\w*)\b|\bamigos\b", "who is online"), (r"\bdonde (?:estoy|estamos)\b|\ba que estoy jugando\b", "where am i"),
                (r"\b(?:equipamientos?|loadouts?)\b", "loadout"), (r"\bque hora es\b", "what time is it"), (r"\bquien eres\b|\btu nombre\b|\bcomo te llamas\b", "who are you"), (r"^\W*(?:hola|hey|buen[oa]s (?:dias|tardes|noches))\b(?:\W+\w+){0,2}\W*$", "hello"), (r"\bgracias\b", "thank you"), (r"\bayuda\w*\b|\bque (?:sabes|puedes) hacer\b", "help"))}
CLASS = {"titan": "titan", "chasseur": "hunter", "arcaniste": "warlock", "jager": "hunter", "warlock": "warlock", "cazador": "hunter", "hechicero": "warlock"}
def understand(lang, text):
    """The question in English if we know it, otherwise as it was."""
    if lang not in RULES: return text
    f = fold(text); go = re.search(REMIND[lang], f)
    if go:
        rest, frest = text[go.end():], f[go.end():]; day = re.search(TOMORROW[lang], frest)
        m = re.search(r"\b" + WITHIN[lang] + " " + SPAN[lang], frest); a = None if m else re.search(AT[lang], frest); cut = [x.span() for x in (m or a, day) if x]
        if not m and not a: return "remind me"
        when = "in %d minutes" % _minutes(lang, m) if m else "at %s:%s%s" % (a["h"], a["mi"] or a.groupdict().get("mj") or "00", " tomorrow" if day else "")
        for s, e in sorted(cut, reverse=True): rest = rest[:s] + " " + rest[e:]
        what = re.sub(r"\s+", " ", rest).strip(" .!?,"); what = what[re.match(LEAD[lang], fold(what) + " ").end():].strip() if what else ""
        return ("remind me %s to %s" % (when, what)).strip() if what else "remind me " + when
    q = re.sub(r"[?!.,;:¿¡]+", " ", f).strip()
    if re.search(HOME[lang], q): return text
    m = re.search(LEGEND[lang], f); x = m and text[m.start("x"):].strip(" ?!.,¿¡«»\"")
    if x and not re.search(OURS[lang], fold(x)): return ("lore of " if m["sure"] else "tell me about ") + x
    if re.search(STRONG[lang], q) and not re.search(r"\bloadouts?\b", q): return "equip my strongest " + ("weapons" if re.search(GUNS, q) and not re.search(ARMOR, q) else "armor" if re.search(ARMOR, q) and not re.search(GUNS, q) else "gear") + (" but keep my exotic" if re.search(KEEP, q) else "")
    for what, english in ((BRING, "bring me my "), (FIND, "where is my ")):
        m = re.search(what[lang], f); x = m and text[m.start("x"):].strip(" ?!.,¿¡«»\"")
        if x and not any(re.search(rule, fold(x)) for rule, _ in NEW[lang] + RULES[lang]): return english + x
    for rule, english in NEW[lang] + RULES[lang]:
        if re.search(rule, q):
            if english == "focus": m = re.search(SPAN[lang], q); return "focus for %d minutes" % _minutes(lang, m) if m else "focus"
            if english == "loadout": return "loadout " + re.sub(r"\w+", lambda m: str(NUM[lang].get(fold(m[0]), m[0])), text)
            if "power" in english: return english + "".join(" my " + CLASS[w] for w in q.split() if w in CLASS)
            return english
    return text
