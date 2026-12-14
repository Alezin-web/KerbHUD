## 0.21.0

![What's new in 0.21](novidades-0.21.0.png)

**New modules** (hidden at first: turn them on in the modules menu)
* **Weather & Wind**: compass with the car seen from above and the arrow on the side the wind comes from ("headwind", "from front right"...), wind speed, track temperature in large type, rain, air, humidity, rubber, sky and the wetness bar (Dry → Flooded). Two looks (**Classic** vertical and **Bar** horizontal), compass with the arrow only or with cardinal points (iRacing), size from 40% to 200%, separate background and data opacity, wind in km/h, m/s or mph, and options to show it or not in the garage and in replays.
* **Brakes**: temperature of each disc over the car seen from above (cold, ideal, hot, very hot; steel or carbon range, automatic by class), pressure at each wheel, brake bias, pedal with **ABS** and **LOCK**, and the **performance of each braking zone** (entry → exit speed, peak G, distance, time and how long ABS worked), with the session best in purple and the list of previous ones. iRacing does not publish disc temperatures: it shows pressure only.
* **Engine + Hybrid**: water, oil, boost (or oil pressure), engine map and the game's warnings (water hot, oil pressure, overheating...). On hybrids: battery %, live **DEPLOY**/**REGEN**, power in kW, deploy left this lap, mode/regen, e-motor temperature and the battery graph for the last 30 to 120 s.
* **Track notes**: write a note for each corner (Config → **Track notes...**), saved per track. As you approach, the module shows the corner (C5), the distance and the note, plus the following one and the general note. Corners follow the Track Map numbering.
* **Lap history**: all your laps in the session with the gap to your best, sectors, fuel used and top speed; best lap in green (purple if it is the class best), pit laps marked, and on top the best, average, consistency and theoretical lap.
* **Pit limiter**: shows up in the pits with your speed against the limit (green on target, red above), a bar up to the limit, the time in the pit lane and a flashing **"TURN ON THE LIMITER!"** if you enter without it. The limit comes from iRacing; on LMU pick it in the options (50, 60, 80 or 100 km/h).

**OBS link (Browser Source)**
* Config → **OBS link (Browser Source)...**: shows the overlay in OBS without screen capture. A link for the **whole overlay** (each module in its screen position) or for **a single module**, with a transparent background, sharp with Windows scaling, at 15 to 60 frames per second. Option **"show only in OBS"** (hides it from your screen). Works only on your own PC and only draws while OBS is watching.

**Standings and Relative**
* **Customizable header and footer** (new **Header and footer** tab): pick the items and their order — session, clock, SOF, incidents, lap, drivers, air and track temperature, humidity, oil, TC, ABS, brake bias, best and last lap, my iRating, local time, track time, leader lap, circuit and grip. The last item sticks to the right; what the simulator does not report disappears by itself.
* **Per-driver tags in the Standings** (optional): animated checkered flag when finished, black flag, purple (session best) and green (personal best) stopwatch and pit time, next to each row, in 4 sizes.
* **Flag and faster-class alert in the Relative** (optional): a strip on the Relative's edge (top, bottom or sides) with the flag (yellow, blue, red, debris with red stripes, Safety Car/FCY on LMU...) and the faster class coming from behind ("HYPER 0.9s · +1 LMP2"), with a colored border and the borders-joining animation.

**Fixes**
* **Edit-mode red square**: it now hugs the module (before it covered the whole window, bigger than the drawing). Dragging an edge or corner changes the scale keeping the drawing's proportions with the opposite side fixed; clicking the transparent margin only moves it.

## 0.20.4

**Fixes**
* **Standings: the "NRG" title no longer shows when the first class in the list has no NRG.** Before, in a race where the first class (for example LMP2) has no virtual energy, the "NRG" title still showed in the header even though that class has no column. It now only shows when the first class has NRG; classes that have it keep the column.

## 0.20.3

**Fixes**
* **LMU: the overlay no longer stays on screen in the menus.** When you leave the session or are in the game's menus (which stop updating data), the overlay showed the last data forever. Now, after ~4 s without updates, it understands there is no session and clears/hides (in the "Only on track"/"Only in garage" modes). A pause longer than 4 s also clears the overlay until the game resumes.
* **Spotter: the inner pill now slides in and out through the ends of the capsule.** When a car approaches, the pill enters from the end the car comes from (from below if it comes from behind, from above if it comes from ahead), moves with it, and when the car passes and leaves your side it exits through the other end and the capsule fades. Before, it stayed stuck at the end and only vanished with the fade. The rest of the Spotter is unchanged.
* **Spotter (Classic Bar): the inner bar now also slides in and out through the ends of the frame**, like the capsule pill, instead of sitting still and blinking. The look is unchanged, it only gained the animation.

## 0.20.2

**New**
* **Standings in the race:** new option "Race: hide the time columns until someone completes a lap" (off by default). With it on, the time columns only show once the first driver completes a lap.

**Fixes**
* **LMU: the overlay no longer pops up out of nowhere in the garage after practice or qualifying ends.** When the session is over and your car is in the garage (monitor screen), the overlay now goes away and stays away, instead of appearing and vanishing by itself while the game switches sessions. If you head back out on track (cool-down lap) it keeps showing. Nothing changes in the race: the final result stays on screen.
* **Standings (practice and qualifying): the times now show as soon as *anyone* sets a lap time.** Before, the time columns (best, last, int, gap) only showed once *you* had completed a lap, even with other drivers already timed. The option is now called "Practice/Qualy: hide the time columns until someone sets a time".
* **Standings: the NRG column only takes room in the classes that have virtual energy.** Classes without NRG (for example LMP2 next to Hypercar and GT3) end before the column, and the module background is narrower there too (stepped), with no empty space on the right. It applies when NRG is the last column (the default order).

## 0.20.0

![What's new in 0.20](novidades-0.20.0.png)

**New**
* **Row colors and highlights (Standings and Relative)**, in the new **Colors** tab of the Config window:
  * **My row color and intensity** (11 colors), and optional highlight of **direct rivals** (car ahead and behind) with their own color.
  * **Zebra** on/off and **row background opacity** (0 to 100%).
  * **Color of each class** (the first 4, numbered from the fastest) on the badge, stripe and number.
  * **Text color and background per column**: name, best lap, last lap, gap and interval (Standings); name and gap (Relative).
  * **Row theme**: dark (default), light or high contrast, and **colorblind mode** (blue/orange instead of green/red).
* **Number and text format (Standings and Relative)**, in the new **Texts** tab of the Config window:
  * **Gap decimals** (automatic, 1, 2 or 3) and **sign** (+/-) on or number only.
  * **Lap time decimals** (Standings): 1:23.456, 1:23.45 or 1:23.4.
  * **Text on the leader row** (Standings): dash, LEAD, zero or blank.
  * **Driver name**: normal, UPPERCASE or lowercase; left, centered or right aligned; and **extra width** for the name column.
* **Laps in Standings**, in the new **Laps** tab of the Config window and two new columns (off by default):
  * **Recent best lap**: the best of each driver's last 3, 5 or 10 laps.
  * **Pace change**: the last lap minus the lap N laps earlier (green = got faster, red = slower).
  * **Colored last lap** (optional): purple when it is the class best, green when the driver beat their own best.
  * **Class best lap**: purple pill (as always), purple text only, or no highlight.
* **More Relative customization** (Relative Config):
  * **Proximity highlight**: the row of the car ahead and/or behind lights up when it gets within 0.5 to 5 s (separate limits, own color); stronger the closer it is.
  * **Approach colors**: cars closing in and pulling away get different colors, stronger the faster.
  * **Faster-class warning** for a car arriving from behind, with the distance in meters.
  * **Color of +1L / -1L** (cars a lap ahead or behind) of your choice.
  * **Cars in the garage/off track** (dimmed) can be turned off; up to **10 cars** ahead and behind.
  * **Column order** (number, name, license, iRating) and **extra row height**, without changing text size.
* **New Standings columns** (off by default, under "Columns"):
  * **Car model**, **pit stops**, **laps in the current stint** and **positions gained/lost in the last minute**.
  * **Penalties** and **pit request** for each driver (LMU, which reports them) and **your car's integrity** (damage per region, level colors).
  * Option to show the **energy (NRG) percentage** in the level color (green, yellow, red).
  * Stops and stint are counted by KerbHUD when the game does not report them; counting starts when you join mid-session.
* **Standings structure** (new **Structure** tab and new groups under **Columns**):
  * **Favorites**: type names (or part of them) and `#car number` separated by commas; these drivers are **always visible** (with "…" where positions are skipped) and **highlighted** in the chosen color.
  * **Blank line between classes** (multiclass).
  * **Header items**: choose time, incidents, lap, number of drivers and, optionally, **SOF** and **air and track temperature**.
  * **Different columns in practice, qualifying and race**: three column sets, switched automatically by session.
  * **Interval (Int) with its own settings**: decimals, sign and leader text separate from the gap.
* **Automatic profiles** (Settings > new **Automatic profiles** tab): KerbHUD switches the layout by itself according to the **game, track and car**. One rule per line, `game | track | car => layout` (an empty field matches anything; track and car match by part of the name; the most specific rule wins). The switch happens once, a few seconds after joining the session; switching the layout by hand holds until the track or car changes. Off by default.
* **Wheel size** (Inputs Config): 100%, 125% or 150%. At the larger sizes the wheel degrees number is hidden (no room).
* **New columns now widen the Standings:** turning a column on (from the menu or the settings) widens the window right away instead of squeezing or covering the columns already on. Turning it off shrinks it back.
* **Compact look for the Standings** (Config > General): narrower columns, so the module is less wide.
* **Temperature in the Relative footer:** track, air or both. (In the Standings it stays under Structure > Header items.)
* **Track Map:** corner numbers (calculated from the track shape, counted from the start line) and a mark where each sector starts (S2, S3...). Each one can be turned on or off in the module options.


## 0.19.7

**Fixes**

## 0.19.6

**New**
* **Standings: times only after your first lap** (practice and qualifying; option "Practice/Qualy: times (best, last, int, gap) only after my first lap", **on by default**). For those who keep Standings always visible, the list shows only position, number, name, license and iRating, and the time columns (best, last, int and gap) appear once you complete a lap. In the race, and for those who turn the option off, nothing changes. The columns come in with an animation (fade and slide) when you complete the lap. If the window is narrow, the time columns only show if they fit.
* **Overlay monitor in the main window too** (Overlay menu, "Overlay monitor"), besides the tray.

## 0.19.5

**New**
* **Choose the overlay's monitor** (tray, "Overlay monitor"). Moves all windows to the chosen monitor keeping the arrangement you built. The default is "Windows primary": the overlay follows whichever monitor Windows sets as primary, even if that changes.

**Fixes**
* **iRacing: the grid is no longer scrambled after qualifying.** In the race, while cars were entering the track (before the start and during the formation lap), Standings and Relative showed the order of whoever had already entered the track, so your position jumped around (P2, then P3...) until everyone reached the grid. Now the grid order, from the qualifying result, applies until the start. After the start it goes back to the usual live order.

## 0.19.4

**New**
* **Animated iRating gain/loss** (Standings and Relative; option "Animate the iRating gain/loss", on by default). When the projection changes (e.g. +30 becomes +42), the number rolls to the new value and the pill pulses green (up) or red (down).

**Fixes**
* **iRacing: the result no longer changes when the race ends and drivers leave.** After the chequered flag, cars going to the pits, the garage or disconnecting made Standings and Relative "adapt" and moved everyone behind up a position. Now, once the race is over, the game's official classification is used, and whoever leaves the track or the list stays where they were, with the FIN status and a dimmed row (60%).

## 0.19.3

**New**
* **Standings: the status (PIT, OUT, GAR, DSQ, FIN) is now its own column.** It used to be attached to the driver name; now it is in Config, Standings, "Columns" tab ("Status"), can be turned on/off and moved in "Column order". By default it still sits right after the name, and old layouts keep that position.
* **iRating: choose the look of the gain/loss** (Config, Standings and Relative, "iRating: look of the gain/loss"). "Arrows" keeps the usual one; "Coloured pill" shows the iRating in a green or red pill with the signed value (+36 / -50). In the compact Relative only the background tint is shown.
* **Standings: option "Show the SR (licence points, e.g. A 2.2)"**, off by default. In Relative the SR option already existed.
* **Standings: option "SOF of each class"**, off by default: shows each class's SOF in its header (iRacing).

## 0.19.2

**New**
* **Logos and flags on first run:** if they are missing, KerbHUD asks once whether it may download them (in the background, never overwriting your files). If you already downloaded them or have your own files, no question appears, and answering "Not now" means it is not asked again (you can still download from the tray menu).
* **Easier module settings:** in Standings, the columns and their order sit side by side in their own "Columns" tab instead of at the bottom of a long list. On small screens the window scrolls and never grows past the screen. Telemetry got a "Channels" tab the same way.

## 0.19.1

**Fixes**
* **Standings (LMU): drivers from old matches no longer stay in the list.** When you moved to another match on the same track, those from the previous one (dimmed, with their last lap) kept showing. The list is now cleared when the session clock goes back in time or when none of the old rivals is still there.
* **New option in Config, Standings:** "Show drivers who left the session (dimmed, with their last lap)". On (default) keeps the usual behaviour; off, anyone who leaves the server disappears from the list immediately.
* **Relative: "Show iRating" now works.** The option existed but hid nothing; when unchecked, the iRating pill (with the ▲/▼ change) disappears from every row.
* **Relative: new option "Fit the panel to the number of drivers".** On (default, as it always was), the panel only has rows for the cars that exist. Off, it keeps a fixed size (ahead + you + behind) and your car stays on the same row, with the empty places left blank.
* **DigFlag (iRacing only): the blue flag now has the yellow stripe running diagonally through the middle**, like the simulator's. In LMU it stays all blue.
* **Relative: name format** (Settings, Relative, "Driver name"): full (Alex Emanuel), first initial (A. Emanuel) or last initial (Alex E.), so names need not be cut with "…" in the compact look.
* **Relative: new compact/narrow look** (Config, Relative: "Compact look"). The design width drops from 650 to 470: names cut short with "…", license in a single pill ("A 2.2"), iRating without the change and tighter columns. Turning it on narrows the window by itself, keeping the text size.

## 0.19.0

![What's new in 0.19](novidades-0.19.0.png)

**More customizable Relative and Fuel**
* **Relative:** in Config, Relative, you can hide the **race time**, the **lap (Lap)**, the **SR** and the **DR**. With no race time and no lap, the whole footer goes away and the module gets shorter.
* **Fuel:** choose the **rows** (AVG, LAST = last lap, TARGET = how much you must use per lap to reach the end, MAX, MIN), the **columns** (USE, LAPS, ADD, END) and whether the last laps are shown. The module fits whatever stays on. The default is the same as before.

**New modules: Stint and per-wheel Slip angle**
* **New SLIP ANGLE module** (off by default): the slip of each wheel (FL/FR on top, RL/RR below) as animated bars growing from the centre outwards, with the current value in white, the recent **peak** in orange and a red mark on the bar. Only **Le Mans Ultimate** reports this (estimated from the tyre contact velocities); in iRacing the module says there is no data.
* **New STINT module** (off by default; turn it on in the modules menu): summarises the run since the last pit exit: laps, time, fuel used, average (pit laps and very slow laps excluded), best lap and tyre wear, consistency (± spread of the good laps next to the average) and a table of the last laps (3, 5 or 8) with time, gap to the stint's best, fuel and tyre wear for each lap. In/out laps show as PIT on a reddish row. It only uses what the sim reports; anything missing shows as "-".

**Track Map**
* **Track Map: yellow line on sectors under yellow flag** (LMU). The sector's stretch is highlighted in yellow on the track; KerbHUD learns where each sector starts from your car's sector changes. iRacing only reports the sector limits, not which one is yellow, so nothing is drawn there. It can be turned off in the Track Map options.

**Inputs**
* **Inputs: fuel-saving lights (an estimate, off by default).** When fuel (or energy in LMU) won't last to the end at your pace, the Inputs module shows 5 lights above the speed that fill as you near the point where you should lift off before braking, and all light up (green, "LIFT≈") between that point and the brake zone. The point is an **estimate** from your last clean lap (brake zones after full-throttle straights) and how much you need to save per lap; it only appears after a lap without a pit stop. Enable it in the Inputs module options.

**More customizable Standings**
* **Column order:** in Config, Standings, "Column order": pick a column and use Move up/Move down. The module width does not change.
* **Session status:** show only the icon (R, Q, P), only the name (RACE, QUALIFY, PRACTICE) or both.
* **Last-lap gain/loss:** new optional "Δ Last" column: how far each car's last lap was from the best lap it had before it (green = beat its own best, red = behind it). Without a previous best it shows "—". Per sector, the Delta module has the option "Sectors: show how far the last lap was from your best sector".
* **Tyres as letters:** in "Tyre style" pick "Letters" and the column shows, for example, MMMM (Medium all round) or HHMM (front Hard, rear Medium), each letter in the compound colour. The game reports only front and rear.
* **LMU, tyres:** when the front and rear compounds differ, the column shows both tyres side by side (can be turned off). The game reports only front and rear, not each wheel.

**Standings:** new option **iRating: show how much you are gaining/losing (race)**: ▲/▼ with the projected (estimated) change next to the iRating, like in Relative. On in new layouts; existing saved layouts keep it off so the module does not change size (turn it on in Settings if you like).

**Indicator panel (replaces Status)**
* The **Status** module is now **Indicators**: coloured stripes that light up when something matters: **START** (start lights in LMU; ready/set/go in iRacing; "GO" right after), **YELLOW** (with the distance and side of the nearest car under yellow, e.g. "<250m" on the left, "230m>" on the right; only LMU reports which cars are under yellow), **BLUE**, **FINISH**, **PIT REQ**, **PIT STOP**, **SPEEDING** (in the pits above the limit, when the game reports the limit: iRacing), **REPAIRS** (with the repair time), **LOW FUEL** and **TRAFFIC** (distance to the car ahead and how many cars are within 5 s and 10 s).
* More detail: **PIT STOP** shows the pit clock (stays highlighted a few seconds after leaving), **LIMITER** (pit limiter on, with the speed), **SPEEDING** with the largest excess and time over the limit (manual limit in Settings, for when the game does not report it), **DISQUALIFIED**, **BLUE** with its duration and the class of the car behind (estimate), **YELLOW** also behind ("-25m") with configurable range ahead and behind, **TRAFFIC** after leaving the pits shows how soon the car coming from behind arrives and **LOW FUEL** with a configurable lap threshold.
* Pick **only the lit ones** (the panel disappears when nothing matters) or **all always visible** (dimmed when inactive), the maximum number of lit stripes and which indicators to use.
* It only lights with real data: what the game does not report never lights. The **version** and **connection** now show in the main window's status bar.
* In already saved layouts the panel starts at the size Status had: enlarge the window to see every stripe.

**New modules: Weather and Weather forecast**
* **Weather:** **air** and **track** temperature, **rain** now and **dry track** (%). °C/°F option.
* **Weather forecast** (separate module): now + 4 slots, with a sky icon, temperature and rain chance.
* They only show what the simulator reports. The **forecast** depends on the simulator publishing it; today neither one does in shared memory, so outside DEMO the module says "No forecast published by the simulator" instead of making one up.
* On in new layouts (Race and Practice). In already saved layouts they start **hidden**: turn them on from the tray menu.

**Standings:** new option **SOF (strength of field) in the footer** (iRacing; on by default): computed with the iRacing formula over the iRatings of your class.

**Slip angle**
* **Telemetry:** new **Slip angle** channel (off by default; turn it on in Settings, Telemetry, Channels): -20° to +20° graph and the value beside it.
* **Inputs:** options **Show slip angle in the graph** and **Show the slip angle number** (both off by default).
* It is the **car body angle** (where the nose points versus where the car travels), computed from the car velocity; it is not each tyre slip, which the games do not report. Positive = the car travels to the right of the nose. Stopped, slow or in reverse, no value is shown ("-").

**Tyres and Car Damage**
* **The window follows the options:** turning on a Standings column (iRating, Δ Last...) or switching the Car Damage/Tyres view **expands the window** at the same text scale instead of hiding the last columns (such as NRG).
* **Compact tyres:** in Settings, Tyres, pick the **Compact** view: a 2x2 grid with only the tyre **inner layer** temperatures (left / centre / right), LMU-style. The module can be much smaller. iRacing does not report an inner layer, so it shows the temperature it does report. The default stays the full view.
* **Car Damage as text or figure:** in Settings, Car Damage, pick **Figure** (car from above, now with **suspension symbols** on each wheel) or **Text** (Aero / Body / Susp / Tyre, with large letters and its own wider, shorter window shape). Anything the game does not report shows "n/a". Suspension: the game only reports a detached wheel; Tyre: flat tyre.

## 0.18.0

![What's new in 0.18](novidades-0.18.0.png)

**Radar** (new options in Config, Radar; all can be turned on and off)
* **Car colors by situation:** leader, same lap, laps ahead, laps behind and car in the pits, instead of the class color (the proximity alert becomes an outline). Optional: the default is still by class.
* **Distance rings:** 1 (default), 3 or none, with the distance written on each ring if you want; center cross and 45° marks optional; radar background optional.
* **Cars fade out gradually at the edge** of the range instead of "jumping" in and out.
* **Cars rotated as they are on track (LMU):** each car is drawn in the direction it really points. On iRacing the game does not provide this, so they stay straight.

**Lap delta and sectors** (new DELTA module in Config)
* **Delta to your best lap:** big number (green = faster, red = slower) and a bar with ±1/±2/±5 s scale. On iRacing it uses the game's own delta when valid; on LMU (and when the game gives none) it is computed from your best clean lap recorded in the session. With no reference it shows "no reference", never an invented number.
* **Times and sectors:** current, last and best lap; S1–S3 sectors colored (green = equal/better than your best sector, yellow = slower) and **theoretical best lap** (sum of best sectors). Sectors, bar and theoretical are optional.

**Friction circle and pace** (new modules in Config)
* **FRICTION CIRCLE:** lateral G x longitudinal G (acceleration up, braking down) with a trail of the last seconds, the recent peak marked and the total G; range (1.5 to 4 G) and trail are configurable. Uses the G the game itself reports; with no G, nothing is drawn.
* **PACE:** last lap and the average of the last 3 or 5 laps of the car ahead and the car behind (in my class) compared with mine, and how much per lap the gap between us is shrinking (green) or growing (red). Pit or very slow laps are left out of the average.

**Pit estimate and fuel saving** (new modules in Config)
* **PIT ESTIMATE:** measures each of your stops in the session (time in the pit area and the real LOSS compared with driving on track) and uses the average of the latest stops as the estimate for the next one. It also shows which class position you would rejoin in (cars behind you within the loss would pass you) and how much to refuel. Before the first stop it only uses the loss typed in the options (0 = measured only); otherwise it shows "-".
* **FUEL SAVING:** how much to burn per lap to reach the end without stopping (level / laps to go + reserve), compared with your measured average ("save X% per lap"), plus a current-lap bar: used so far vs what the target allows. Works with virtual energy on LMU. With no race end defined there is no target.

**Rivals** (new module in Config)
* **RIVALS:** the cars right ahead of and behind you (up to 5 each side, your class only or all classes) with position, number, name, time gap to you (negative = ahead, positive = behind), last and best lap, how many pit stops they have made and their tire. Pit stops are counted by KerbHUD since it started watching the session (the game does not report them). Each column can be turned on or off; anything the game does not report stays blank.

**Tires in the Standings**
* Each row's tire is now a **thin ring in the compound color** (red soft, yellow medium, white hard, blue wet, green intermediate), with a black center and no letter, and a thin dark outline so it stays visible over the driver's gold row. The old style (ring with a colored letter) is still available in Config, Standings, "Tire style".

**Capsule spotter**
* The side-car warning is now a **vertical capsule with an orange outline** and an **inner pill that slides up and down** with the car's position (top = ahead, bottom = behind), moving smoothly; when the car leaves, the capsule fades out. With two cars on the same side two pills appear. On LMU the pill follows the real position; on iRacing the game only says a car is alongside, so the position is estimated from the track distance of the nearest car (with cars on both sides at once it cannot tell which is which and the pill stays in the middle). The old bar is still available in Config, Spotter, "Style".
* **Spotter: together or separate windows, distance and width:** in Config, Spotter, the **"Windows"** option chooses between **together** (one window with both sides) and **separate** (each side in its own window, to move and size each one wherever you like; when switching, the windows reuse the current position). You can adjust the **distance between the capsules** and the **capsule width**. The **red frame now hugs the capsules** and follows those options; dragging the frame edge or corner resizes **keeping the proportion** (the frame no longer stretches to one side only: the whole spotter grows or shrinks).

**Throttle: peaks only on the line itself**
* **Removed the purple marking** of downshift peaks (and the white dot that was briefly tested): the peak now shows only on the throttle line itself, at the moment of the downshift. The line is now **thicker** so the thin peaks show up well ("Throttle line thickness" option: thin, normal, thick), in Inputs and Telemetry. The line can also show **what the car received** (default) instead of just the pedal: the **auto-blip** (the throttle the car adds by itself on downshifts) now shows as a peak on the line. The "Throttle line shows" option goes back to the pure pedal whenever you want. On iRacing it comes from `Throttle` and on LMU from `mFilteredThrottle`.

**Lap and stint history in CSV**
* **Every lap you complete is written to a file** (CSV spreadsheet, opens straight in Excel) in one folder per session under `dados/historico` (named by date, time, sim, track and session). `voltas.csv` has lap, stint, type (normal, pit entry, pit exit), time, sectors, overall and class position, fuel, lap consumption, energy (LMU), tyre, car and time of day; `stints.csv` summarizes each stint (laps, duration, average, best, final fuel, average consumption). Anything the game does not provide is left **blank**, never invented; the consumption of a lap with a refuel is also blank. Files are only written inside KerbHUD's own data folder.
* In English the CSV uses commas and dots (in Portuguese: semicolons and decimal commas). It can be turned off in Window, "Save lap and stint history (CSV)", and the folder opens from Tools, Open folder (or the tray).
* **Delta: average of the last 5 laps** (clean laps, from 2 on), optional in Config, Delta.

**First launch**
* **On first launch KerbHUD now sits in one corner of the screen** (left, about 38% of the width) with **all the race modules already on, just small**, fitted without overlapping and leaving most of the screen free for the game. Turn off what you do not want in Config, or drag and resize to enlarge. The Practice layout was also rearranged so modules do not overlap. Saved layouts are not affected; "Restore default layouts" applies the new arrangement.

## 0.17.15.2 — Patch: hotfix

**Fixes**
* **Inputs cut off on some monitors:** text size is a fraction of the monitor WIDTH while the window height is a fraction of the HEIGHT, so on monitors with another aspect ratio (16:10, ultrawide, etc.) the window was too short and the content was cut off at the bottom, and changing the scale did not help. The window now grows by itself until the content fits and, if it is made smaller than that, the text shrinks instead of being cut.
* **DigiFlag in Le Mans Ultimate:** the yellow flag got stuck after another flag (e.g. blue) and returned to yellow. The "normal" value of each sector now adapts continuously (2-minute window) and a change in all sectors at once does not count as a sector yellow.
* **End-of-race flag (LMU):** it now shows when you cross the finish line and stays for 25 s (before it depended only on the session phase, which changes late).

**Improvements**
* **Smoother overlays:** the screen timer is now precise (it used to be irregular on Windows), Windows uses a 1 ms timer while KerbHUD is open, the screen waits less for the game-reading thread, and slow-changing modules (Standings, Relative, Map, Tyres, Fuel, Damage) repaint at their own rate (10 to 20 times per second) instead of every frame, leaving CPU for the fast ones (Inputs, Telemetry, Radar, DigiFlag). The default "Screen refresh" goes from 30 to 60 frames/s (users on the old default are updated once; your choice afterwards is respected).

## 0.17.15.1 — Patch: hotfix

**Fixes**
* **Throttle blips on downshifts:** they were not showing in game. A downshift is now recognised even when the game passes through neutral (clutch) and the blip may come slightly before or after the gear engages (heel-and-toe).
* **RPM LEDs (Le Mans Ultimate):** the game does not report the shift-light RPM, so KerbHUD **learns your shift RPM** from your full-throttle upshifts (using the maximum RPM until it learns) and the LEDs fill up to it.

**Removed**
* The experimental live-tyre option via the `.ibt` (it did not work in iRacing). Tyres keep showing the last reading from the pits.

## 0.17.15

**New**
* **Throttle blips on downshifts:** in the Inputs graph and in Telemetry, the throttle line right after a downshift (heel-and-toe) turns **purple**. It can be turned off in Config → Inputs/Telemetry.

**Fixes**
* **Live Int/Gap (iRacing, race):** they used to update only when crossing the finish line. They are now computed on every read from each car's track position and estimated time to that point, always relative to the car's own class. If the game does not report the class lap time, the game's value is still used.
* **RPM LEDs (iRacing):** they now use the same RPMs as the car's in-game shift light (first LED, last LED and when it blinks) instead of an approximation. Le Mans Ultimate does not provide those values, so there it is still an approximation.

## 0.17.14.2 — Patch: tyres in iRacing

**Fixes**
* **Tyres (iRacing):** a real diagnostic (Porsche 992 Cup, up to 231 km/h) showed iRacing **does not update** carcass temperature, wear or pressure while the car is on track: the values stay frozen at what they were before leaving the pits. KerbHUD now notices this (identical values for 8 s while moving) and shows **"LAST READING"** in the title instead of passing the frozen value off as live data. Zero values also no longer count as a reading (before they could show as 0 °C/0%). With no reading yet it shows "No tyre reading yet: iRacing may only report in the pits". For this car iRacing does not report the current pressure (only the garage cold pressure), so it shows "-".

**Under the hood**
* **Diagnostics (iRacing):** the output of `Diagnostico-iRacing.bat` now includes a `pneus_brutos` line with the raw tyre values iRacing sends (carcass and surface temperature, wear, pressure) and whether the car is on track or in the pits. It helps investigate why tyres do not show in some cases. Nothing changes in the overlay.

## 0.17.14.1 — Patch: fixes

**Fixes**
* **Suggest an improvement:** the button (main window, Help menu and tray) opened the GitHub page instead of the KerbHUD form. It now opens the form, which sends without an account.

**Under the hood**
* New automated test that prevents repeated methods in the interface, which is what caused this bug.

## 0.17.14 — Suggestions without an account and blue flag in DigiFlag

* **Suggest an improvement, no account:** the button now opens a KerbHUD window (idea, why, simulator and optional contact) and sends it to the creator over the internet. Before sending it shows what will be sent (only the text, the simulator, the KerbHUD version and the contact if you fill it in) and asks for your confirmation; nothing from your computer is sent. Limit of one suggestion per minute. With no internet you can copy the text or open it on GitHub (which needs an account).
* **Inputs — ABS/TC:** when **ABS** acts the panel pulses **gold** (border and soft tint), and the **brake bar and line** turn gold; when **TC** acts, the same happens to the throttle bar and line. In **Telemetry** the brake line (ABS) and throttle line (TC) also turn gold where they acted. Can be turned on/off in Config (on by default). iRacing only reports ABS; TC comes from LMU.
* **Inputs — wheel lock-up:** a **blue dot** appears outside the lines (strip at the top of the graph and on top of the brake bar) when a wheel locks. LMU only: it is **calculated** from tyre slip (thresholds *to be confirmed in-game*); iRacing does not report this. Can be turned off in Config.
* **Inputs — steering wheel:** new "Steering wheel" option: **Classic, GT, Formula**, **My image** (a PNG, JPG, WEBP or BMP you choose) or **No wheel**. KerbHUD ships no brand-name wheel images; use your own.
* **Fade in and out:** with "On track only"/"In the garage only" (and when toggling modules) modules now fade in and out instead of popping.
* **DigiFlag:** shows **only one flag at a time**, with no small dots for the others. Blue has priority over yellow: with both active the panel is fully blue. (Before, yellow showed with a blue dot.)

## 0.17.13 — Improvement suggestions and update notice

* **Suggest an improvement:** new button in the main window and items in the Help and tray menus. It opens the project's new-suggestion page on GitHub, with a text template (including the KerbHUD version); you write and send it with your own GitHub account. KerbHUD sends nothing by itself.
* **More visible update notice:** when there is a new version, a **green banner** appears at the top of the main window ("New version X available" with "See what's new and update" and "Not now" buttons) and an item at the top of the tray menu. The tray balloon notifies once per version. "Not now" hides the banner for that version; a newer version notifies again.
* KerbHUD now re-checks every 6 hours (before, only on start), since it stays open in the tray for days. It never opens windows by itself: in the middle of a race that would take focus from the game, and installing is always your action.

## 0.17.12 — Tires: temperature first

* **Tires:** temperature is now the highlight of each tire (big number in the temperature colour + the three zones); wear is smaller, below (before, the big wear number with a bar looked like "load").
* **iRacing:** temperature now comes first from the carcass (which updates while driving); the surface one is only used if the carcass one does not exist. *Still to be confirmed in the game.*
* **Diagnostics (LMU):** now shows the raw tire values (zone temperatures, carcass, inner layer, load, pressure and ideal temperature) to check exactly what the game sends.

## 0.17.11 — Optional Standings in practice/qualy and top bar fix

* **Standings in Practice and Qualy:** new option "Practice/Qualy: hide until someone sets a lap time" (Standings Config; on by default, as before). When off, Standings shows from the start with **all drivers** (those without a time come after, with "—"), with no waiting message.
* **Top bar:** with Header L and Drivers XS the bar ran into the column titles; it now shrinks by itself just enough to fit.

## 0.17.10 — Header and driver size in Standings

* **Standings — Header size** (XS, S, M, L): changes the top bar (time, incidents, lap, drivers and the column titles). **Driver size** (XS, S, M, L): changes the driver rows and the class headers. "S" is the usual size. The top bar shrinks by itself just enough to never run into the column titles (for example Header L with Drivers XS).

## 0.17.9 — Scale by the red square and new Standings options

* **Scale without scrolling:** the mouse wheel no longer resizes anything. In edit mode, **drag the red square** (edge or corner) on Standings and Inputs: text and window change together, keeping the proportion, and the opposite side stays put. Dragging no longer removes rows or columns; use the Rows options for that. Ctrl + wheel is still transparency.
* **Standings — Rows:** "Top rows" (default 3) and "Rows around me" (default 7): **type any number you want** (up to 40). Shows the top of your class, a gap, then a window with you in the middle. Replaces the old row limit.
* **Standings — Other classes:** "top cars" and "cars near me" (default 1 and 1), also typed. **0 and 0 hides the other categories** (and their headers).
* **Standings — Font:** pick any font installed on Windows ("Default" is the current one).
* The Broadcast preset got its own counts. The window height is still the row limit.

## 0.17.8 — Seconds in the session time

* **Session time with seconds:** the top bar of Standings and Relative now shows the total with seconds too (`00:20:07 / 00:45:00`, previously `00:45m`).

## 0.17.7 — Manufacturer from the team in Le Mans Ultimate

* **Manufacturer logo in LMU:** the car name in LMU only mentions the team ("Proton Competition 2025 #99"). KerbHUD now has its own team/number → manufacturer table (cross-checked with TinyPedal's list), so Hypercars and GTs show the right brand, including teams that run different cars per class.
* Fixed: teams whose name contains a brand (e.g. "AF Corse", "Alpine Elf") in LMP2 cars were shown as Ferrari/Alpine; LMP2 is always Oreca.
* A team not in the table still gets no logo (nothing is invented); adjust it in `brand_overrides.json` — your rules always win.

## 0.17.6 — General review

* **The overlay no longer freezes on a read error:** before, any unexpected error while reading the simulator silently stopped the capture until you restarted the program. Now the error is logged, reading continues and, if it does not go away, KerbHUD reconnects by itself.
* **Error log:** new `kerbhud.log` file (Help → Open log file) to send me when something goes wrong.
* **Error-proof settings:** a corrupted or invalid `settings.json` no longer stops the app from opening (the bad file is kept as `settings.json.bad`) and it is now written safely.
* **iRacing:** odd session text no longer blocks reading. **Updater:** waits for the program to close more reliably, retries when a file is in use, deletes nothing if the copy fails and handles odd GitHub replies.
* Unused code cleanup and more tests.

## 0.17.5 — Live position on iRacing

* **Live Standings and Relative in iRacing races:** the official iRacing position only changes when a car crosses the finish line. Now, in a **race**, KerbHUD works out the order from each car's position on track (completed laps + part of the current lap), so overtakes show up right away.
* You can go back to the official position in Config → Settings → "iRacing: live race position".
* Nothing changes in practice and qualifying: there the order is by best lap, which only changes when someone completes a lap.

## 0.17.4 — iRacing Track Map

* **Track Map on iRacing without "SEM POSIÇÃO DO CARRO":** iRacing does not publish the car position, so the outline is now computed from speed and heading. Just drive **one full lap**, from one start line to the next (the accumulated error is corrected by the lap itself). Other cars are placed by their lap position.
* If the drawing comes out **mirrored** compared with the iRacing map, turn on "Mirror the track outline" in the Track Map options (module config).
* New Track Map messages: "waiting for the start line" and "lap discarded".

## 0.17.3 — Replay and Track Map on iRacing

* **"On track only" now works in replays:** on iRacing, the replay, the results screen and the gap between sessions no longer count as track (or garage). With "On track only" or "In the garage only" the overlay hides on those screens; only "Always" and DEMO show.
* **Track Map records on tracks with the pit lane along the start straight** (like Navarra): the pit lane now helps complete the outline instead of keeping it from ever finishing.
* **Track Map warning** when a lap is discarded for not closing, instead of staying stuck at the same percentage.

## 0.17.2 — Ready for GitHub

* **Updates with zero setup:** KerbHUD already knows where to look for new versions (official repository `Alezin-web/KerbHUD`). The *Repository* field in Config → Settings → Update only needs filling if you use a different one.
* **Cleaner release notes:** the "New version available" box shows the text in your language only, without markup.
* **New GitHub page:** bilingual README (Portuguese first) with images, hotkeys and FAQ.

## 0.17.1 — Isolated tests

* Fix in the automated tests only: two tests read the real SimOverlay folders on your PC and failed. No change to the program.

## 0.17.0 — Now it's KerbHUD

![KerbHUD](banner-0.17.0.png)

* **New name and new identity:** SimOverlay is now **KerbHUD** — a *kerb* is the red-and-white rumble strip of a race track. New **logo** (a K with cut corners over the kerb), icon, banners and this panel in the KerbHUD look.
* **User guide:** on the **first run** (and in *Help → User guide*) the program shows how the window works, edit mode and **every hotkey**, with an illustrated diagram.
* **Your stuff comes along:** SimOverlay's settings and data folders (logos, flags, layouts...) are **copied** to KerbHUD automatically on first run, nothing is deleted. The folder and the `.exe` are now called KerbHUD.

## 0.16.0 — Visibility, language and a free taskbar

* **"On track only" and "In the garage only" now really work:** the overlay only appears when the simulator is connected and the driver is actually on track (or in the garage). With the game closed, in the menus or without a car, **only "Always" shows it**. **DEMO mode** is always shown, whatever the rule.
* **Language:** Settings → General → *Language* (Automatic, Português or English). Applies after a restart. The README is now bilingual.
* **The overlay no longer covers the taskbar, the tray or menus:** while you use the taskbar, a tray menu or the Start menu, the overlay steps off "always on top" and returns by itself when focus goes back to the game.

## 0.15.1 — KerbHUD icon

* The **KerbHUD icon** (the logo: a K over a kerb) shows in the main window, dialogs and the **taskbar** (it would otherwise show Python's icon).
* The `.exe` uses this icon too.

## 0.15.0 — Update at a glance and what's new

![What's new](banner-0.15.0.png)

### Update
* **Version bar on the home screen:** shows the installed version and the **Check for updates** button. When there is a new version the bar says so and the button becomes **Download and install**.
* After updating, the program restarts and shows these notes.

### What's new (this panel)
* It appears the **first time** you open the window and **after every update**, showing only what changed since the last time you saw it.
* To read it again any time: **Help → What's new**.

## 0.14.0 — Widgets, data folder and updates

![Data folder](pasta-dados.png)

### Interface
* **Widgets tab:** each module with on/off, **Config** (module options, applied instantly) and a visibility rule.
* Main window with menus; closing the window **minimizes to the tray**.

### Folders
* `logos`, `flags`, `badges`, `layouts` and `tracks` now live inside **`dados`**. What you already had is **copied** automatically, nothing is deleted.

### Updates
* **Help → Check for updates**: downloads from GitHub, verifies the SHA-256 and installs, without touching the `dados` folder.

## 0.13.0 — Main window

* Main window with **Modules** and **Layouts** tabs and a status footer.
* Close = minimize to tray; **Quit** really exits.

## 0.12.0 — Settings, hotkeys and layouts

* **Settings** window (general, hotkeys, Le Mans Ultimate).
* Editable hotkeys; new: next/previous layout and skip DEMO stage.
* Layouts: rename, duplicate, export and import.
* Files to build the **.exe** (`Gerar-exe.bat`).
