"""
Batalha Pokémon usando a PokeAPI (https://pokeapi.co/).
Escolha times, veja tipos, vantagens/desvantagens e principais golpes.
"""

from __future__ import annotations

import random
import re
import sys
from dataclasses import dataclass, field
from typing import Any

import requests

BASE = "https://pokeapi.co/api/v2"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "poke-batlle/1.0 (educational)"})

_cache: dict[str, Any] = {}


def get_json(url: str) -> dict[str, Any]:
    if url in _cache:
        return _cache[url]
    r = SESSION.get(url, timeout=30)
    r.raise_for_status()
    data = r.json()
    _cache[url] = data
    return data


def pokemon_types(data: dict[str, Any]) -> list[str]:
    slots = sorted(data.get("types", []), key=lambda t: t.get("slot", 0))
    return [t["type"]["name"] for t in slots]


def type_damage_relations(type_name: str) -> dict[str, list[str]]:
    url = f"{BASE}/type/{type_name}"
    t = get_json(url)
    rel = t.get("damage_relations", {})
    out: dict[str, list[str]] = {}
    for key in (
        "double_damage_from",
        "half_damage_from",
        "no_damage_from",
        "double_damage_to",
        "half_damage_to",
        "no_damage_to",
    ):
        out[key] = [x["name"] for x in rel.get(key, [])]
    return out


def defensive_multiplier(attacker: str, defender_types: list[str]) -> float:
    mult = 1.0
    for d in defender_types:
        rel = type_damage_relations(d)
        if attacker in rel["no_damage_from"]:
            mult *= 0.0
        elif attacker in rel["double_damage_from"]:
            mult *= 2.0
        elif attacker in rel["half_damage_from"]:
            mult *= 0.5
    return mult


def all_type_names() -> list[str]:
    url = f"{BASE}/type"
    page = get_json(url)
    names = [r["name"] for r in page.get("results", [])]
    return sorted(n for n in names if n not in ("unknown", "shadow"))


def summarize_defense(def_types: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Retorna (super_efetivo_contra_mim, pouco_efetivo, imunes)."""
    super_eff: list[str] = []
    resist: list[str] = []
    immune: list[str] = []
    for atk in all_type_names():
        m = defensive_multiplier(atk, def_types)
        if m == 0:
            immune.append(atk)
        elif m >= 2:
            super_eff.append(atk)
        elif m < 1 and m > 0:
            resist.append(atk)
    return super_eff, resist, immune


def summarize_offense(atk_types: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Tipos que meus tipos STAB atingem bem / mal / imunes."""
    strong: set[str] = set()
    weak: set[str] = set()
    immune: set[str] = set()
    for t in atk_types:
        rel = type_damage_relations(t)
        strong.update(rel["double_damage_to"])
        weak.update(rel["half_damage_to"])
        immune.update(rel["no_damage_to"])
    strong -= immune
    weak -= immune
    return sorted(strong), sorted(weak), sorted(immune)


def stat_value(data: dict[str, Any], name: str) -> int:
    for s in data.get("stats", []):
        if s["stat"]["name"] == name:
            return int(s["base_stat"])
    return 1


def fetch_move_summary(pokemon_data: dict[str, Any], limit: int = 8) -> list[dict[str, Any]]:
    moves = pokemon_data.get("moves", [])
    summaries: list[dict[str, Any]] = []
    for entry in moves[:40]:
        murl = entry["move"]["url"]
        try:
            md = get_json(murl)
        except requests.RequestException:
            continue
        power = md.get("power")
        if power is None:
            continue
        summaries.append(
            {
                "name": md.get("name", entry["move"]["name"]).replace("-", " ").title(),
                "type": md.get("type", {}).get("name", "?"),
                "power": int(power),
                "accuracy": md.get("accuracy"),
                "damage_class": md.get("damage_class", {}).get("name", "physical"),
            }
        )
    summaries.sort(key=lambda x: (-x["power"], x["name"]))
    return summaries[:limit]


def print_pokemon_brief(data: dict[str, Any]) -> None:
    name = data["name"].title()
    types = pokemon_types(data)
    hp = stat_value(data, "hp")
    atk = stat_value(data, "attack")
    deff = stat_value(data, "defense")
    spa = stat_value(data, "special-attack")
    spd = stat_value(data, "special-defense")
    spe = stat_value(data, "speed")
    print(f"\n  === {name} ===")
    print(f"  Tipos: {', '.join(types)}")
    se, res, im = summarize_defense(types)
    print("  Defesa — sofre muito de:", ", ".join(se) if se else "(nenhum em destaque)")
    print("  Defesa — resiste a:", ", ".join(res) if res else "(nenhum em destaque)")
    if im:
        print("  Defesa — imune a:", ", ".join(im))
    st, wk, im2 = summarize_offense(types)
    print("  Ataque (STAB) — super efetivo em:", ", ".join(st) if st else "(varia pelo golpe)")
    print("  Ataque (STAB) — pouco efetivo em:", ", ".join(wk) if wk else "(nenhum em destaque)")
    if im2:
        print("  Ataque (STAB) — sem efeito em:", ", ".join(im2))
    moves = fetch_move_summary(data)
    print("  Principais golpes (por poder base na API):")
    for m in moves:
        acc = m["accuracy"]
        acc_s = f"{acc}%" if acc is not None else "—"
        print(
            f"    • {m['name']} [{m['type']}] Poder {m['power']} | "
            f"{m['damage_class']} | Precisão {acc_s}"
        )
    print(
        f"  Stats base — HP {hp} | Atk {atk} | Def {deff} | "
        f"SpA {spa} | SpD {spd} | Spe {spe}\n"
    )


def normalize_identifier(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"\s+", "-", s)
    return s


def load_pokemon(identifier: str) -> dict[str, Any]:
    ident = normalize_identifier(identifier)
    url = f"{BASE}/pokemon/{ident}"
    return get_json(url)


@dataclass
class BattleMon:
    key: str
    data: dict[str, Any]
    max_hp: int
    hp: int
    moves: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_api(cls, identifier: str) -> BattleMon:
        data = load_pokemon(identifier)
        hp = max(10, stat_value(data, "hp") * 2 + 20)
        moves = fetch_move_summary(data, limit=6)
        if not moves:
            moves = [
                {
                    "name": "Tackle",
                    "type": "normal",
                    "power": 40,
                    "accuracy": 100,
                    "damage_class": "physical",
                }
            ]
        return cls(
            key=data["name"],
            data=data,
            max_hp=hp,
            hp=hp,
            moves=moves,
        )


def stab_multiplier(move_type: str, mon_types: list[str]) -> float:
    return 1.5 if move_type in mon_types else 1.0


def effectiveness_move(move_type: str, target_types: list[str]) -> float:
    m = 1.0
    for t in target_types:
        rel = type_damage_relations(t)
        if move_type in rel["no_damage_from"]:
            m *= 0.0
        elif move_type in rel["double_damage_from"]:
            m *= 2.0
        elif move_type in rel["half_damage_from"]:
            m *= 0.5
    return m


def pick_move(mon: BattleMon) -> dict[str, Any]:
    for i, mv in enumerate(mon.moves, 1):
        print(f"  {i}) {mv['name']} [{mv['type']}] — {mv['power']}")
    while True:
        raw = input("  Golpe (número): ").strip()
        if not raw.isdigit():
            print("  Digite um número válido.")
            continue
        idx = int(raw) - 1
        if 0 <= idx < len(mon.moves):
            return mon.moves[idx]
        print("  Índice fora da lista.")


def damage_dealt(
    attacker: BattleMon,
    defender: BattleMon,
    move: dict[str, Any],
) -> int:
    level = 50
    power = int(move["power"])
    atk_types = pokemon_types(attacker.data)
    def_types = pokemon_types(defender.data)
    if move["damage_class"] in ("special",):
        a = max(1, stat_value(attacker.data, "special-attack"))
        d = max(1, stat_value(defender.data, "special-defense"))
    else:
        a = max(1, stat_value(attacker.data, "attack"))
        d = max(1, stat_value(defender.data, "defense"))
    stab = stab_multiplier(move["type"], atk_types)
    eff = effectiveness_move(move["type"], def_types)
    acc = move.get("accuracy")
    if acc is not None and random.randint(1, 100) > int(acc):
        return 0
    base = (((2 * level / 5 + 2) * power * a / d) / 50 + 2) * stab * eff
    factor = random.uniform(0.85, 1.0)
    dmg = int(base * factor)
    return max(1, dmg) if eff > 0 else 0


def choose_team(label: str, size: int) -> list[BattleMon]:
    team: list[BattleMon] = []
    print(f"\n{label}: monte um time de {size} Pokémon (nome ou número na Pokédex).")
    while len(team) < size:
        raw = input(f"  Pokémon {len(team) + 1}/{size}: ").strip()
        if not raw:
            continue
        try:
            mon = BattleMon.from_api(raw)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                print("  Não encontrado na API. Tente outro nome (ex.: pikachu, charizard).")
            else:
                print(f"  Erro de rede/API: {e}")
            continue
        except requests.RequestException as e:
            print(f"  Erro de conexão: {e}")
            continue
        print_pokemon_brief(mon.data)
        ok = input("  Confirmar este Pokémon no time? (s/n): ").strip().lower()
        if ok in ("s", "sim", "y", "yes", ""):
            team.append(mon)
            print(f"  Adicionado: {mon.data['name'].title()}")
    return team


def pick_active(team: list[BattleMon], label: str) -> BattleMon:
    alive = [m for m in team if m.hp > 0]
    if len(alive) == 1:
        return alive[0]
    print(f"\n{label}: escolha o Pokémon ativo:")
    for i, m in enumerate(alive, 1):
        print(f"  {i}) {m.data['name'].title()} — HP {m.hp}/{m.max_hp}")
    while True:
        raw = input("  Número: ").strip()
        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(alive):
                return alive[idx]
        print("  Opção inválida.")


def battle_loop(player_team: list[BattleMon], foe_team: list[BattleMon]) -> None:
    print("\n--- Início da batalha (turnos alternados por velocidade) ---")
    p = pick_active(player_team, "Você")
    f = pick_active(foe_team, "Adversário")

    while any(m.hp > 0 for m in player_team) and any(m.hp > 0 for m in foe_team):
        p = pick_active(player_team, "Você") if p.hp <= 0 else p
        f = pick_active(foe_team, "Adversário") if f.hp <= 0 else f

        spe_p = stat_value(p.data, "speed")
        spe_f = stat_value(f.data, "speed")
        first, second = (p, f) if spe_p >= spe_f else (f, p)

        if first is p:
            mv = pick_move(p)
            dmg = damage_dealt(p, f, mv)
            f.hp = max(0, f.hp - dmg)
            print(f"  {p.data['name'].title()} usou {mv['name']}! Dano: {dmg}. HP inimigo: {f.hp}/{f.max_hp}")
            if f.hp <= 0:
                continue
        else:
            mv = random.choice(f.moves)
            dmg = damage_dealt(f, p, mv)
            p.hp = max(0, p.hp - dmg)
            print(
                f"  {f.data['name'].title()} usou {mv['name']}! Dano: {dmg}. "
                f"Seu HP: {p.hp}/{p.max_hp}"
            )
            if p.hp <= 0:
                continue

        if second is p:
            mv = pick_move(p)
            dmg = damage_dealt(p, f, mv)
            f.hp = max(0, f.hp - dmg)
            print(f"  {p.data['name'].title()} usou {mv['name']}! Dano: {dmg}. HP inimigo: {f.hp}/{f.max_hp}")
        else:
            mv = random.choice(f.moves)
            dmg = damage_dealt(f, p, mv)
            p.hp = max(0, p.hp - dmg)
            print(
                f"  {f.data['name'].title()} usou {mv['name']}! Dano: {dmg}. "
                f"Seu HP: {p.hp}/{p.max_hp}"
            )

    if any(m.hp > 0 for m in player_team):
        print("\n*** Você venceu! ***")
    else:
        print("\n*** Adversário venceu! ***")


def battle_mon_to_client(mon: BattleMon) -> dict[str, Any]:
    sp = mon.data.get("sprites", {})
    art = sp.get("other", {}).get("official-artwork", {}).get("front_default") or sp.get("front_default")
    return {
        "name": mon.data["name"],
        "id": mon.data.get("id"),
        "hp": mon.hp,
        "maxHp": mon.max_hp,
        "moves": mon.moves,
        "types": pokemon_types(mon.data),
        "sprite": art,
        "stats": {s["stat"]["name"]: int(s["base_stat"]) for s in mon.data.get("stats", [])},
    }


def battle_mon_from_client(d: dict[str, Any]) -> BattleMon:
    stats_list = [{"base_stat": int(v), "stat": {"name": k}} for k, v in d["stats"].items()]
    types_list = [{"slot": i + 1, "type": {"name": tn}} for i, tn in enumerate(d["types"])]
    spr = d.get("sprite")
    data: dict[str, Any] = {
        "name": d["name"],
        "id": d.get("id"),
        "stats": stats_list,
        "types": types_list,
        "sprites": {
            "front_default": spr,
            "other": {"official-artwork": {"front_default": spr}},
        },
    }
    return BattleMon(
        key=d["name"],
        data=data,
        max_hp=int(d["maxHp"]),
        hp=int(d["hp"]),
        moves=d["moves"],
    )


def pokemon_detail_bundle(identifier: str) -> dict[str, Any]:
    mon = BattleMon.from_api(identifier)
    data = mon.data
    types = pokemon_types(data)
    se, res, im = summarize_defense(types)
    st, wk, im2 = summarize_offense(types)
    moves = fetch_move_summary(data, limit=8)
    sp = data.get("sprites", {})
    art = sp.get("other", {}).get("official-artwork", {}).get("front_default") or sp.get("front_default")
    return {
        "id": data["id"],
        "name": data["name"],
        "display_name": data["name"].replace("-", " ").title(),
        "types": types,
        "sprite": art,
        "defense": {"weak_to": se, "resists": res, "immune": im},
        "offense": {"super_effective": st, "not_very": wk, "immune": im2},
        "moves": moves,
        "stats": {s["stat"]["name"]: int(s["base_stat"]) for s in data.get("stats", [])},
        "battle": battle_mon_to_client(mon),
    }


def run_speed_turn(p: BattleMon, f: BattleMon, player_move_idx: int) -> list[str]:
    """Um turno completo (dois golpes se ambos sobreviverem)."""
    log: list[str] = []
    spe_p = stat_value(p.data, "speed")
    spe_f = stat_value(f.data, "speed")
    first, second = (p, f) if spe_p >= spe_f else (f, p)
    pm = p.moves[player_move_idx]

    if first is p:
        dmg = damage_dealt(p, f, pm)
        f.hp = max(0, f.hp - dmg)
        log.append(
            f"{p.data['name'].title()} usou {pm['name']}! Dano: {dmg}. "
            f"(Inimigo {f.hp}/{f.max_hp} HP)"
        )
        if f.hp <= 0:
            return log
        mv = random.choice(f.moves)
        dmg2 = damage_dealt(f, p, mv)
        p.hp = max(0, p.hp - dmg2)
        log.append(
            f"{f.data['name'].title()} usou {mv['name']}! Dano: {dmg2}. "
            f"(Seu {p.hp}/{p.max_hp} HP)"
        )
    else:
        mv = random.choice(f.moves)
        dmg = damage_dealt(f, p, mv)
        p.hp = max(0, p.hp - dmg)
        log.append(
            f"{f.data['name'].title()} usou {mv['name']}! Dano: {dmg}. "
            f"(Seu {p.hp}/{p.max_hp} HP)"
        )
        if p.hp <= 0:
            return log
        dmg2 = damage_dealt(p, f, pm)
        f.hp = max(0, f.hp - dmg2)
        log.append(
            f"{p.data['name'].title()} usou {pm['name']}! Dano: {dmg2}. "
            f"(Inimigo {f.hp}/{f.max_hp} HP)"
        )
    return log


def main() -> None:
    print("PokeAPI — simulador de time e batalha simples.")
    print("Fonte de dados:", BASE)
    try:
        n = int(input("Quantos Pokémon por time? (1–3, padrão 1): ").strip() or "1")
    except ValueError:
        n = 1
    n = max(1, min(3, n))

    try:
        player = choose_team("Jogador", n)
        foe = choose_team("Adversário", n)
    except KeyboardInterrupt:
        print("\nEncerrado.")
        sys.exit(0)

    battle_loop(player, foe)


if __name__ == "__main__":
    main()
