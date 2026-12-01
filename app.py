from flask import Flask, render_template, request, jsonify
import analizador as A
import automatas as AU

app = Flask(__name__)

def arbol_json(n):
    return {"etq": n.etq, "lexema": n.lexema, "hijos": [arbol_json(h) for h in n.hijos]} if n else None

def a_json(r):
    return {"entrada": r["entrada"], "valido": r["valido"], "mensaje": r["mensaje"], 
            "pos": r["pos"], "pedido": r["pedido"],
            "tokens": [{"token": t, "lexema": l, "pos": p} for t, l, p in r["tokens"]],
            "arbol": arbol_json(r["arbol"])}

def analizar_texto(texto):
    return [A.analizar(l) for l in str(texto).splitlines() if l.strip()]

@app.route("/")
def index():
    return render_template("index.html", automatas=AU.datos())

@app.route("/api/analizar", methods=["POST"])
def analizar():
    datos = request.get_json(silent=True) or {}
    return jsonify([a_json(r) for r in analizar_texto(datos.get("texto", ""))])

@app.route("/api/archivo", methods=["POST"])
def archivo():
    f = request.files.get("archivo")
    if not f: return jsonify({"error": "No se recibió archivo"}), 400
    texto = f.read().decode("utf-8", errors="ignore")
    return jsonify([a_json(r) for r in analizar_texto(texto)])

if __name__ == "__main__":
    app.run(debug=True)