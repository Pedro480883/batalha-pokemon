"""
Interface web da batalha Pokémon (grade com imagens).
Execute: python pokemon_web_app.py
Abra http://127.0.0.1:5000 no navegador.
"""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify, render_template, request

from poke_battle import (
    BASE,
    battle_mon_from_client,
    battle_mon_to_client,
    get_json,
    pokemon_detail_bundle,
    run_speed_turn,
)

app = Flask(__name__)


def _parse_id_from_pokemon_url(url: str) -> int:
    return int(url.rstrip("/").split("/")[-1])


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/catalog")
def api_catalog():
    offset = max(0, request.args.get("offset", 0, type=int))
    limit = min(48, max(1, request.args.get("limit", 24, type=int)))
    page = get_json(f"{BASE}/pokemon?offset={offset}&limit={limit}")
    items: list[dict[str, Any]] = []
    for r in page.get("results", []):
        pid = _parse_id_from_pokemon_url(r["url"])
        name = r["name"]
        art = (
            f"https://raw.githubusercontent.com/PokeAPI/sprites/master/"
            f"sprites/pokemon/other/official-artwork/{pid}.png"
        )
        items.append({"id": pid, "name": name, "artwork": art})
    return jsonify(
        {
            "items": items,
            "offset": offset,
            "limit": limit,
            "total": page.get("count", 0),
            "has_next": page.get("next") is not None,
        }
    )


@app.get("/api/pokemon/<path:identifier>")
def api_pokemon_detail(identifier: str):
    try:
        return jsonify(pokemon_detail_bundle(identifier))
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": str(e)}), 404


def _serialize_teams(pt: list, ft: list) -> tuple[list, list]:
    return (
        [battle_mon_to_client(m) for m in pt],
        [battle_mon_to_client(m) for m in ft],
    )


def _next_alive_index(team: list, after: int) -> int | None:
    n = len(team)
    for step in range(n):
        j = (after + 1 + step) % n
        if team[j].hp > 0:
            return j
    return None


@app.post("/api/turn")
def api_turn():
    body = request.get_json(silent=True) or {}
    try:
        pt = [battle_mon_from_client(x) for x in body["playerTeam"]]
        ft = [battle_mon_from_client(x) for x in body["foeTeam"]]
        p_i = int(body["playerActive"])
        f_i = int(body["foeActive"])
        mi = int(body["moveIndex"])
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": f"Dados inválidos: {e}"}), 400

    if not pt or not ft or p_i >= len(pt) or f_i >= len(ft):
        return jsonify({"error": "Times inválidos."}), 400
    p, f = pt[p_i], ft[f_i]
    if p.hp <= 0 or f.hp <= 0:
        return jsonify({"error": "Pokémon ativo precisa ter HP."}), 400
    if mi < 0 or mi >= len(p.moves):
        return jsonify({"error": "Golpe inválido."}), 400

    logs = run_speed_turn(p, f, mi)
    winner: str | None = None
    need_player_switch = False

    if f.hp <= 0:
        logs.append(f"{f.data['name'].replace('-', ' ').title()} desmaiou!")
        nxt = _next_alive_index(ft, f_i)
        if nxt is None:
            winner = "player"
        else:
            f_i = nxt
            logs.append(
                f"Inimigo enviou {ft[f_i].data['name'].replace('-', ' ').title()}!"
            )

    if winner is None and p.hp <= 0:
        logs.append(f"{p.data['name'].replace('-', ' ').title()} desmaiou!")
        if not any(m.hp > 0 for m in pt):
            winner = "foe"
        else:
            need_player_switch = True

    ps, fs = _serialize_teams(pt, ft)
    out: dict[str, Any] = {
        "logs": logs,
        "playerTeam": ps,
        "foeTeam": fs,
        "playerActive": p_i,
        "foeActive": f_i,
        "winner": winner,
        "needPlayerSwitch": need_player_switch,
    }
    if need_player_switch and winner is None:
        out["benchOptions"] = [j for j, m in enumerate(pt) if m.hp > 0]
    return jsonify(out)


@app.post("/api/switch-player")
def api_switch_player():
    body = request.get_json(silent=True) or {}
    try:
        pt = [battle_mon_from_client(x) for x in body["playerTeam"]]
        ft = [battle_mon_from_client(x) for x in body["foeTeam"]]
        p_i = int(body["playerActive"])
        new_i = int(body["newPlayerActive"])
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": f"Dados inválidos: {e}"}), 400

    if new_i < 0 or new_i >= len(pt) or pt[new_i].hp <= 0:
        return jsonify({"error": "Pokémon inválido no banco."}), 400
    f_i = int(body.get("foeActive", 0))
    if f_i >= len(ft):
        return jsonify({"error": "Estado inválido."}), 400

    ps, fs = _serialize_teams(pt, ft)
    return jsonify(
        {
            "logs": [f"Você escolheu {pt[new_i].data['name'].replace('-', ' ').title()}!"],
            "playerTeam": ps,
            "foeTeam": fs,
            "playerActive": new_i,
            "foeActive": f_i,
            "needPlayerSwitch": False,
            "winner": None,
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
