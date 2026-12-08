from flask import Flask, render_template, abort
import xml.etree.ElementTree as ET
from pathlib import Path

app = Flask(__name__)

DATA_DIR = Path(".")
COUNTRY_CODES = {"France", "Belgique", "Canada", "Suisse"}
COUNTRY_LABELS = {
    "France": "Франция",
    "Belgique": "Бельгия",
    "Canada": "Канада",
    "Suisse": "Швейцария",
}


def collect_stimuli():
    """Собирает список стимулов и стран, для которых есть файл <country>_<stimulus>.xml."""
    stimuli_map = {}
    for path in DATA_DIR.glob("*.xml"):
        name = path.stem
        if "_" not in name:
            continue
        country, stimulus = name.split("_", 1)
        if country not in COUNTRY_CODES:
            continue
        stimuli_map.setdefault(stimulus, set()).add(country)

    result = []
    for stimulus in sorted(stimuli_map.keys()):
        # порядок стран — как в COUNTRIES, а не алфавитный
        ordered = [c for c in COUNTRY_CODES if c in stimuli_map[stimulus]]
        result.append(
            {
                "name": stimulus,
                "countries": ordered,
                "country_labels": [COUNTRY_LABELS[c] for c in ordered],
            }
        )
    return result


@app.route("/catalog")
def catalog_page():
    return render_template("catalog.html", stimuli=collect_stimuli())


@app.route("/")
def main_page():
    return render_template("main_page.html")


@app.route("/<stimulus>/<country>")
def stimulus_page(stimulus, country):
    if country not in COUNTRY_CODES:
        abort(404, description=f"Неизвестная страна: {country}")

    xml_path = DATA_DIR / f"{country}_{stimulus}.xml"
    if not xml_path.exists():
        abort(404, description=f"Файл {xml_path.name} не найден")

    tree = ET.parse(xml_path)
    root = tree.getroot()

    reactions = []
    for stim in root.iter("stimulus"):
        for reaction in stim.findall("reaction"):
            freq = int(reaction.get("frequency", 0))
            if freq <= 1:  # пропускаем реакции с частотой 1
                continue
            text_el = reaction.find("text")
            pos_el = reaction.find("pos_sequence")
            text = text_el.text.strip() if text_el is not None and text_el.text else ""
            pos = pos_el.text.strip() if pos_el is not None and pos_el.text else ""
            reactions.append(
                {
                    "text": text,
                    "pos": pos,
                    "freq": freq,
                    "type": reaction.get("type", ""),
                }
            )

    reactions.sort(key=lambda r: (-r["freq"], r["text"]))
    top10 = reactions[:10]

    # Общее количество реакций (сумма частот по всему файлу)
    total_freq = sum(r["freq"] for r in reactions) or 1
    max_freq = top10[0]["freq"] if top10 else 1

    # Доля от общего количества
    for r in top10:
        r["share"] = r["freq"] / total_freq * 100

    # --- Данные для графа ---
    max_f = max((r["freq"] for r in reactions), default=1) or 1
    min_f = min((r["freq"] for r in reactions), default=1)
    graph_reactions = reactions
    nodes = [{"id": "__stimulus__", "label": stimulus, "center": True, "freq": None}]
    edges = []
    for i, r in enumerate(graph_reactions):
        nid = f"n{i}"
        t = (r["freq"] - min_f) / (max_f - min_f) if max_f > min_f else 1.0
        length = int(220 - 180 * t)
        nodes.append(
            {
                "id": nid,
                "label": r["text"],
                "center": False,
                "freq": r["freq"],
                "pos": r["pos"],
                "length": length,
            }
        )
        edges.append(
            {
                "from": "__stimulus__",
                "to": nid,
                "length": length,
                "freq": r["freq"],
                "width": 1 + 5 * (r["freq"] / max_f),
            }
        )

    return render_template(
        "stimulus.html",
        stimulus=stimulus,
        country=country,
        reactions=top10,
        max_freq=max_freq,
        total_freq=total_freq,
        graph_nodes=nodes,
        graph_edges=edges,
    )


if __name__ == "__main__":
    app.run(port=5000, debug=True)
