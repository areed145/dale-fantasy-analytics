# Usage: python scripts/seed_from_notes.py <season-notes.md> data/seed/starters_2026.csv
# Rebuilds the seed starters CSV from the weekly scoring table in the season notes.
import re, csv, sys
txt = open(sys.argv[1]).read()
sec = txt.split("## Weekly scoring history")[1].split("**Season so far")[0]
slots = ["QB","RB","RB","WR","WR","TE","W/R/T","K","DEF"]
pos = {"Daniels":"QB","Purdy":"QB","Gibbs":"RB","Jeanty":"RB","Etienne":"RB","Mason":"RB","E. Wilson":"RB",
"London":"WR","McConkey":"WR","Tate":"WR","Q. Johnston":"WR","D. Wicks (IR)":"WR","Kraft":"TE","Goedert":"TE",
"Myers":"K","Santos":"K"}
full = {"Daniels":"Jayden Daniels","Purdy":"Brock Purdy","Gibbs":"Jahmyr Gibbs","Jeanty":"Ashton Jeanty","Etienne":"Travis Etienne Jr.",
"Mason":"Jordan Mason","E. Wilson":"Emanuel Wilson","London":"Drake London","McConkey":"Ladd McConkey","Tate":"Carnell Tate",
"Q. Johnston":"Quentin Johnston","D. Wicks (IR)":"Dontayvion Wicks","Kraft":"Tucker Kraft","Goedert":"Dallas Goedert",
"Myers":"Jason Myers","Santos":"Cairo Santos"}
w = csv.writer(open(sys.argv[2],"w",newline=""))
w.writerow(["season","week","team_id","slot","player","position","points","projected","final"])
for line in sec.splitlines():
    if not re.match(r"\| \d+\*? \|", line): continue
    cells = [c.strip() for c in line.strip("|").split("|")]
    wk = cells[0].rstrip("*")
    for slot, cell in zip(slots, cells[3:]):
        m = re.match(r"(.+?) ([\d.]+)/([\d.]+)", cell)
        name, pts, proj = m.groups()
        if slot == "DEF":
            p, fn = "DEF", name + " DEF"
        else:
            p, fn = pos[name], full[name]
        w.writerow([2026, wk, 8, slot, fn, p, pts, proj, "1"])
