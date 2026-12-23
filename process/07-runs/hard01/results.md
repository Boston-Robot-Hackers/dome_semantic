# hard01 — the hard-case recording (2026-12-23)

TF39.12's recording: nine listed objects, driven with the pad, naming on,
ending back at the start. Recorded as `~/.dome/bags/hard01` (542 MB), map
saved as `hard01`.

Files: `sheet.csv` (the user's list, dictated), `objects.json` and
`names.jsonl` (the live run), `crops/` and `crops.png` (the 27 crops sent,
with the name each got), `objects_replay.json` (the recording replayed
through the package offline, no names).

**The camera was not publishing until 08:33,** four minutes after slam's
first key scan: `dome_vision` had configured but was never activated.
Activated by hand. The live run and the recording both begin there.

## Scores, against the sheet as corrected (2026-12-23)

Ten listed objects; the column and the refrigerator are fixed rows.

| Object | Live | Replay |
|---|---|---|
| Fresca can | kept, "can": right; a second object beside it | kept |
| small box | kept, "box": right | kept |
| photo box | kept, "box": right | kept |
| Diet Coke can | kept, "can": right | kept |
| roll of tape | kept, "tape": right, 0.21 m off | kept; a second object beside it |
| tape dispenser | kept, "box": **wrong** | kept |
| big box | wall | wall |
| Diet Coke can at the big box | none: part of the big box's object | none |
| Fresca carton | wall | wall |
| book | dropped | dropped |
| **Kept of 10** | **6** | **6** |
| Names of the kept | 5 right, 1 wrong | none sent |
| Kept, on no row | 16 | 10 |

## How the sheet was corrected

The dictated sheet had nine rows, three with estimated positions. From the
crops (`crops.png` live; `crops_replay.png`, every object of the replay
whatever its status) and the user:

- **The small box is one box:** the marker and "Green Tea" are two of its
  sides. Discovery split it into three objects, 0.17 to 0.28 m from the
  sheet spot; the row's radius is 0.3 m.
- **The Fresca carton** was placed but not dictated. It touches the
  refrigerator and the wall, at about right 1.0, forward -2.6 (the user,
  from `objects.png`); the replay's crop of the object there (#77) shows it.
- **The tape dispenser** is the black thing against the wall at right 1.65,
  forward 1.85 (the replay's crop of #4), not at the dictated 2, 1.5.
- **The roll of tape** is 0.3 m right of the dispenser and 0.3 m from the
  wall, as dictated: right 1.95, forward 1.65. The replay has it there
  (#17), and again 0.2 m and 0.35 m away (#51, #13): one roll, three objects.
- **#58 is a column** and **#67, #73 the refrigerator's corners** (the
  user): fixed rows.
- **The big box stands in front of standing record covers,** with the Diet
  Coke can touching it (the replay's crop of #34). The covers are the
  lidar's "low wall".

**Three rows' positions come from discovery's own objects** (carton,
dispenser, roll), so "off by" means nothing for them; found, missed and
named still hold.

## Conclusions

**1. The existing pipeline finds free-standing objects and loses the rest.**
All six objects standing clear of everything were kept. All four misses
touch something or lie flat:

| Missed | Lost to | Why |
|---|---|---|
| big box | wall rule | 0.14 m from the record covers, which the lidar maps as a piece over 0.40 m long |
| Fresca carton | wall rule | touches the refrigerator and the wall |
| Diet Coke can at the big box | association | 6 cm from the box: one object, which then goes to the wall rule |
| book | see-through rule | 4 cm tall, the height of the floor cut: 32 hits, 62 misses |

The big box has now gone to the wall rule in three runs of four.

**2. An object is often more than one object.** The roll of tape is three
objects in the replay, up to 0.35 m apart; the small box three; the Fresca
can, the Diet Coke can and the photo box two each; one office chair six.
Only the kept copy is counted above, so the score hides this.

**3. Most of what is kept is not a listed object.** 16 kept objects live
(10 in the replay) are on no row: chair legs, the heater, a column, and
bare carpet or baseboard. The sheet lists two fixed things, so the count
is an upper limit on false objects, not a measure of them.

**4. Names are right when the crop shows the object, and nothing warns
when it does not.**

- Kept listed objects: 5 names right of 6. The miss is the tape dispenser,
  "box".
- A blurred Fresca can was "trash can"; a sharper crop of the same can was
  "can".
- The column was "box", for the carton in the background of its crop.
- Carpet and baseboard were "floor", "steps", "rod", "cabinet" and
  "skateboard".

**5. Live and replay agree on the listed objects** (6 of 10 each), once the
sheet was right. They differ in the copies and in what else is kept.

**6. The sheet was the weakest part of the run.** Dictated from memory, it
had one object missing, three positions 0.5 m or more off, and no fixed
things. Three positions were then taken from discovery's own objects.

## Not shown by this run

- **An object taken away:** none was removed.
- **A chair as a listed object,** and anything about 2 cm tall.
- **Whether any of this holds in another room.** `disc3`, `sun01`, `name01`
  and `hard01` are one room, one grid and mostly the same objects, and
  every number in the pipeline was set here.

## Next steps

**1. A second room, before any rule is changed** (the user's concern,
2026-12-23: "overfitting on this particular room").

- Another room, another floor surface if there is one, and objects not used
  so far.
- The same hard cases: touching each other, touching a wall, 0.3 m from a
  wall, flat, and one taken away half way.
- **The sheet written at the robot before driving,** with positions
  measured from the start pose, and the fixed things within 2 m of the path.
- Recorded and run as `hard01` was, with `--run_folder`; then scored live
  and replayed.

**2. Read the two rooms together.**

| The second room shows | Then |
|---|---|
| the same four kinds of miss | they belong to the pipeline: change the rules |
| different misses, or these gone | they belong to this room: do not change the rules for them |
| free-standing objects missed | the numbers set here do not carry over; that comes first |

**3. Changes, each scored on both rooms.**

- `hard01` (with `disc3` and `sun01`) is where a change is worked out. The
  second room is only scored, never used to set a number.
- **A change is kept when it helps here and does not make the second room
  worse.** One that helps here alone is fitted to this room.
- A rule with a physical reason is preferred to a new threshold.
- **Order:** naming first (TF39.13: larger crops, asking again, voting, a
  check on the name), since it depends on the camera and not on the room.
  Then the room-sensitive ones, proposed as steps when the second room has
  been read: the wall rule for objects that touch structure, the
  see-through rule for flat objects, and joining by height so that touching
  things and copies are told apart.

**4. Also to settle:** `dome_vision` configured but did not activate at this
run's start, and four minutes were lost. Not filed.

## A second naming model on the same crops (2026-12-23)

The 27 crops this run sent, named again by Qwen3.5 2B (`qwen3_5-2b`) on the
same Roboflow endpoint and with the same prompt; every answer is in
`names_qwen3_5.json`. Judged by Claude from the crops, not yet by the user.

| Crop shows | Qwen3-VL 2B (the run) | Qwen3.5 2B |
|---|---|---|
| Fresca can, blurred (#34) | trash can | **can** |
| the small box's painted side (#26) | painting | **box** |
| baseboard (#12, #13) | floor, steps | **baseboard**, **baseboard** |
| carpet (#8) | cabinet | **carpet** |
| Diet Coke can (#33) | can | Diet Coke can |
| office chairs (#14, #43, #49, #53, #86) | chair | office chair |
| tape dispenser (#0) | box | charging dock |
| heater (#82) | fan | air purifier |
| carpet with a white strip (#84) | rod | road |
| blurred furniture (#106) | skateboard | turnstile |
| column, carton behind it (#58) | box | box |

- **Five wrong names put right, none made worse;** five stay wrong. The
  other names are the same or more exact.
- **Empty crops are now called what they are.** "baseboard" and "carpet"
  could rule an object out, which no name from the first model could.
- **As fast:** 0.38 s median, 0.79 s at worst.
- **Other models asked for on this endpoint:** Qwen2.5-VL 7B failed to load
  (500), SmolVLM2 timed out at 30 s, PaliGemma 2 was not found, Moondream 2
  is misconfigured, Florence-2 large does not follow the prompt.
- **One room, 27 crops, one judge.** To be repeated on the second room.

## The map reader

`prototypes/proto-1/posegraph_reader.py` failed on this map: the robot came
back to the start, where the odometry pose is near zero and matches junk
bytes. It now keeps only matches with a real heading, at the usual distance
before the scan's time. `disc3` replays to the same object list as before.
