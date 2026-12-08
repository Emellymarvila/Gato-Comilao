"""Gera o SVG animado do Gato Comilão comendo o gráfico de contribuições."""
import base64, json, os, random, sys, urllib.request

P, STEP, MAX_LEN, FISH_PER_GROWTH = 16, 0.25, 14, 3  # célula, s/passo, tamanho máx.
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
THEMES = {
    "github-gato.svg": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    "github-gato-dark.svg": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
}

def contributions():
    if "--demo" in sys.argv:
        return [{d: random.choice([0, 0, 1, 2, 3, 4]) for d in range(7)} for _ in range(53)]
    query = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
      weeks{contributionDays{weekday contributionLevel}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"u": os.environ["GITHUB_USER"]}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    data = json.load(urllib.request.urlopen(req))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{d["weekday"]: LEVEL[d["contributionLevel"]] for d in w["contributionDays"]} for w in weeks]

def sprite(name):
    with open(f"img/{name}.png", "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return f'<image id="{name}" x="{-P/2}" y="{-P/2}" width="{P*1.02}" height="{P*1.02}" href="data:image/png;base64,{data}"/>'

def angle(d):
    return {(1, 0): 0, (0, 1): 90, (-1, 0): 180, (0, -1): 270}[d]

def curve_angle(a, b):  # curva.png tem aberturas para a direita e para baixo
    l, d = (1, 0), (0, 1)
    for k in range(4):
        if {l, d} == {a, b}:
            return k * 90
        l, d = (-l[1], l[0]), (-d[1], d[0])
    return 0

def build(weeks, colors):
    todo = {(x, y) for x, w in enumerate(weeks) for y, v in w.items() if v}
    path = [(0, 0)]  # aparece em cima, à esquerda
    first = {path[0]: 0}
    todo.discard(path[0])

    def andar(tx, ty):  # um passo, primeiro na horizontal
        x, y = path[-1]
        step = (x + (1 if tx > x else -1), y) if tx != x else (x, y + (1 if ty > y else -1))
        path.append(step)
        first.setdefault(step, len(path) - 1)
        todo.discard(step)

    while todo:
        x, y = path[-1]
        andar(*min(todo, key=lambda c: (abs(c[0]-x) + 2*abs(c[1]-y), c)))
    fim = (len(weeks) - 1, max(weeks[-1]))  # último quadradinho de baixo, à direita
    while path[-1] != fim:
        andar(*fim)
    for _ in range(MAX_LEN + 1):  # sai do gráfico pela direita
        andar(path[-1][0] + 1, fim[1])
    n = len(path)
    # tamanho do gato em cada passo: cresce conforme come
    length, eaten, size = [], 0, 3
    tail = []
    t = 0
    while not tail or tail[-1] < n - 1:
        if t < n and first[path[t]] == t and path[t][0] < len(weeks) and weeks[path[t][0]].get(path[t][1], 0):
            eaten += 1
        size = min(MAX_LEN, 3 + eaten // FISH_PER_GROWTH)
        tail.append(max(tail[-1] if tail else -2, t - size + 1))
        t += 1
    total = len(tail) + 8
    dur = total * STEP

    def show(a, b):  # visível do passo a até o passo b
        if b <= a:
            return ""
        times, values = [0], ["inline" if a == 0 else "none"]
        if a > 0:
            times.append(a / total); values.append("inline")
        times.append(b / total); values.append("none")
        return (f'<animate attributeName="display" calcMode="discrete" dur="{dur:.2f}s" repeatCount="indefinite" '
                f'keyTimes="{";".join(f"{v:.5f}" for v in times)}" values="{";".join(values)}"/>')

    def part(name, x, y, ang, a, b):
        anim = show(a, b)
        return anim and (f'<use href="#{name}" display="none" transform="translate({x*P+P/2},{y*P+P/2}) rotate({ang})">{anim}</use>')

    floor, cat = [], []
    for x, week in enumerate(weeks):
        for y, level in week.items():
            box = f'<rect x="{x*P+1}" y="{y*P+1}" width="{P-2}" height="{P-2}" rx="3"'
            floor.append(f'{box} fill="{colors[0]}"/>')
            if level:
                i = first[(x, y)]
                hide = show(0, i) or '<set attributeName="display" to="none"/>'
                floor.append(f'{box} fill="{colors[level]}">{hide}</rect>')
    for i, (x, y) in enumerate(path):
        prev = path[i-1] if i else (x - 1, y)
        nxt = path[i+1] if i + 1 < n else (2*x - prev[0], 2*y - prev[1])
        ahead, behind = (nxt[0]-x, nxt[1]-y), (prev[0]-x, prev[1]-y)
        came = (-behind[0], -behind[1])
        start_tail = next((s for s, v in enumerate(tail) if v >= i), len(tail))
        end_tail = next((s for s, v in enumerate(tail) if v > i), len(tail))
        straight = behind == (-ahead[0], -ahead[1]) or behind == ahead  # reta ou meia-volta
        cat.append(part("corpo" if straight else "curva", x, y,
                        angle(ahead) if straight else curve_angle(behind, ahead), i + 1, start_tail))
        cat.append(part("patas-traseiras", x, y, angle(ahead), max(start_tail, i + 1), end_tail))
        cat.append(part("cabeca", x, y, angle(came), i, i + 1))

    w, h = len(weeks) * P, 7 * P
    defs = "".join(map(sprite, ["cabeca", "corpo", "curva", "patas-traseiras"]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 {w+16} {h+16}" width="{w+16}" height="{h+16}">'
            f'<defs>{defs}</defs>{"".join(floor)}{"".join(cat)}</svg>')

weeks = contributions()
os.makedirs("dist", exist_ok=True)
for file, colors in THEMES.items():
    with open(f"dist/{file}", "w") as f:
        f.write(build(weeks, colors))
    print("gerado:", file)
