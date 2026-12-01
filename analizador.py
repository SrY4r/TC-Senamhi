import re
from collections import OrderedDict

# Tokens y ER para SENAMHI
ER = OrderedDict([
    ("TK_HEADER",   r"HDR"),
    ("TK_DELIM",    r"#"),
    ("TK_ESTACION", r"ST[0-9]{2}"),
    ("TK_VAR_TEMP", r"TMP"),
    ("TK_NUM_REAL", r"-?[0-9]+\.[0-9]+"),
    ("TK_BATERIA",  r"BAT[0-9]{2,3}"),
])

# --- Tokenizador ---
class ErrorLexico(Exception):
    def __init__(self, msg, pos):
        super().__init__(msg); self.pos = pos

def tokenizar(texto):
    toks, i = [], 0
    n = len(texto)
    while i < n:
        for nombre, patron in ER.items():
            m = re.compile(patron).match(texto, i)
            if m and m.end() > i:
                toks.append((nombre, m.group(), i))
                i = m.end()
                break
        else:
            raise ErrorLexico("Símbolo o patrón no reconocido «%s»" % texto[i], i)
    return toks

# --- Gramática y SLR(1) ---
PRODS = [
    ("S'", ["Trama"]),
    ("Trama", ["HDR", "DELIM", "EST", "DELIM", "TMP", "NUM", "DELIM", "BAT"]),
]
TERMINALES = ["HDR", "DELIM", "EST", "TMP", "NUM", "BAT", "$"]
NOTERM = ["Trama"]
MAPA = {"TK_HEADER": "HDR", "TK_DELIM": "DELIM", "TK_ESTACION": "EST",
        "TK_VAR_TEMP": "TMP", "TK_NUM_REAL": "NUM", "TK_BATERIA": "BAT"}
FOLLOW = {"Trama": {"$"}}

def _closure(items):
    items, ch = set(items), True
    while ch:
        ch = False
        for (p, d) in list(items):
            r = PRODS[p][1]
            if d < len(r) and r[d] in NOTERM:
                for k, (l, _) in enumerate(PRODS):
                    if l == r[d] and (k, 0) not in items:
                        items.add((k, 0)); ch = True
    return frozenset(items)

def _goto(I, X):
    return _closure({(p, d + 1) for (p, d) in I
                     if d < len(PRODS[p][1]) and PRODS[p][1][d] == X})

def construir_lr():
    I0 = _closure({(0, 0)})
    estados, trans, work = [I0], {}, [I0]
    while work:
        I = work.pop(0)
        for X in [s for s in (TERMINALES[:-1] + NOTERM)]:
            J = _goto(I, X)
            if J:
                if J not in estados:
                    estados.append(J); work.append(J)
                trans[(estados.index(I), X)] = estados.index(J)
    action, goto = {}, {}
    for i, I in enumerate(estados):
        for (p, d) in I:
            r = PRODS[p][1]
            if d < len(r):
                if r[d] in TERMINALES:
                    action[(i, r[d])] = ("s", trans[(i, r[d])])
            else:
                if p == 0:
                    action[(i, "$")] = ("acc",)
                else:
                    for a in FOLLOW[PRODS[p][0]]:
                        action[(i, a)] = ("r", p)
        for A in NOTERM:
            if (i, A) in trans:
                goto[(i, A)] = trans[(i, A)]
    return estados, action, goto

ESTADOS, ACTION, GOTO = construir_lr()

def prod_str(p):
    return "%s → %s" % (PRODS[p][0], " ".join(PRODS[p][1]))

class Nodo:
    def __init__(self, etq, hijos=None, lexema=None):
        self.etq, self.hijos, self.lexema = etq, hijos or [], lexema

def parse_lr(tokens):
    entrada = [MAPA[t[0]] for t in tokens] + ["$"]
    lex = [t[1] for t in tokens] + ["$"]
    pila, simb, nodos, i, traza = [0], [], [], 0, []
    while True:
        s, a = pila[-1], entrada[i]
        act = ACTION.get((s, a))
        pila_txt = " ".join(str(x) for x in _intercalar(pila, simb))
        rest = " ".join(entrada[i:])
        if act is None:
            esp = sorted({t for (st, t) in ACTION if st == s})
            traza.append((pila_txt, rest, "ERROR"))
            return False, traza, None, "Se esperaba %s pero llegó «%s»" % (" o ".join(esp), a)
        if act[0] == "s":
            traza.append((pila_txt, rest, "d%d" % act[1]))
            pila.append(act[1]); simb.append(a)
            nodos.append(Nodo(a, lexema=lex[i])); i += 1
        elif act[0] == "r":
            p = act[1]; L, R = PRODS[p]
            traza.append((pila_txt, rest, "r%d: %s" % (p, prod_str(p))))
            k = len(R)
            hijos = nodos[-k:]
            del pila[-k:], simb[-k:], nodos[-k:]
            nodos.append(Nodo(L, hijos)); simb.append(L)
            pila.append(GOTO[(pila[-1], L)])
        else:
            traza.append((pila_txt, rest, "acc"))
            return True, traza, nodos[0], "Trama válida"

def _intercalar(pila, simb):
    out = [pila[0]]
    for s, e in zip(simb, pila[1:]):
        out += [s, e]
    return out

def analizar(texto):
    texto = texto.strip()
    res = {"entrada": texto, "valido": False, "tokens": [], "traza": [],
           "arbol": None, "mensaje": "", "pos": None, "pedido": None}
    try:
        toks = tokenizar(texto)
    except ErrorLexico as e:
        res["mensaje"] = "Error léxico: %s (posición %d)" % (e, e.pos)
        res["pos"] = e.pos
        return res
    res["tokens"] = toks
    acept, traza, arbol, msg = parse_lr(toks)
    res["traza"], res["arbol"] = traza, arbol
    if acept:
        res["valido"], res["mensaje"] = True, msg
        res["pedido"] = {
            "estacion": toks[2][1],
            "temp": float(toks[5][1]),
            "bateria": toks[7][1]
        }
    else:
        res["mensaje"] = "Error sintáctico: " + msg
    return res

ER_LENGUAJE = r"HDR#ST[0-9]{2}#TMP-?[0-9]+\.[0-9]+#BAT[0-9]{2,3}"