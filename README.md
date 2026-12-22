# DEEHPLIS (working title)

A pseudo-3D shooter for the Neo Geo Pocket Color, from **Studio So Not Kansai**.

![play](screenshots/play.gif)

Enemies come in from the horizon, small and far, and grow as they reach you. Before each
stage you arm the ship: a weapon for each wing and a special. Twelve stages over three
kinds of ground (open space, a wireframe grid, low flight over hills), each with a boss,
then round again, harder.

A homage to the 1986 polygon shooters. **Original IP:** the ship, the enemies, the bosses,
the stages, the art and the code are all our own. The music is our arrangement of the
opening of Beethoven's *Moonlight Sonata* (1801, public domain). Free ROM, not for sale.

## Controls

| Input | |
|---|---|
| D-pad | Fly |
| A (hold) | Fire both wings |
| B | Special (3 per stage) |
| Option | Pause, with FPS and CPU readings. On the title: music on/off |

## Arming the ship

| Weapon | Fires | From |
|---|---|---|
| TWIN | A fast bolt straight ahead | Stage 1 |
| WIDE | Ahead and out to the side | Stage 1 |
| HOMING | A slow dart that turns onto the nearest enemy | Stage 2 |
| PIERCE | A long bolt that goes through everything | Stage 3 |
| REAR | Ahead and back behind you | Stage 4 |

| Special | Does | From |
|---|---|---|
| BOMB | Hits everything on screen, clears the shots | Stage 1 |
| SLOW | Everything else at half speed for a few seconds | Stage 2 |
| BURST | A few seconds of invulnerability, and some shield back | Stage 3 |

From the second loop everything is unlocked.

## The stages

| # | Stage | Ground | Boss |
|---|---|---|---|
| 1 | Outer Ring | Stars | Warden |
| 2 | Debris Field | Grid | Orrery |
| 3 | Low Pass | Terrain | Warden |
| 4 | Minefield | Stars | Orrery |
| 5 | Picket Line | Grid | Warden |
| 6 | Canyon | Terrain | Monolith |
| 7 | Deep Space | Stars | Orrery |
| 8 | Fleet | Grid | Warden |
| 9 | Badlands | Terrain | Orrery |
| 10 | Dark Ring | Stars | Warden |
| 11 | Siege | Grid | Orrery |
| 12 | The Gate | Terrain | Monolith |

![screens](screenshots/screens.png)

## How the 3D is done

None of the backgrounds costs CPU time.

- **Stars:** a plane of star tiles that scrolls itself.
- **Grid:** horizontal lines in three phases on plane 2, drawn once. Cycling which phase's
  colour is lit makes the floor rush toward you. The converging verticals sit on plane 1.
- **Terrain:** a looping flight over flat-shaded hills, rendered on the PC and cut into
  tiles of 4×4-pixel blocks in three shades. That's 81 tile patterns in all, plus 64
  pre-built maps. The game copies in the next map every four frames.

Ships and enemies are polygon models pre-rendered at several bank angles and three
distances (8×8 far, 16×16 mid, full size near).

## Building

Same toolchain as the other Studio So Not Kansai games: `cc900` under Wine and the T900
binaries from `ngpcbins` (see `toolchain.mk`).

```sh
mkdir -p lib && cp /path/to/system.lib lib/   # the SNK SDK library: never committed
make                                          # -> bin/deehplis.ngp
python3 tools/mkdeehplis.py                   # after changing models, stages or grounds
```

## Testing on the PC

```sh
tools/sim/build.sh
cd /tmp/dp-sim && AUTO=1 GOD=1 SECS=1500 LOGN=600 ./sim   # a bot flies all twelve stages
```

## Status

Played in the PC sim:
- The bot clears all 12 stages and goes into loop 2.
- Peak sprite use is 49 of 64.
- It doesn't drop frames, by the sim's cost estimates. Those estimates were too low for
  REDXEHT, so check the pause screen's CPU reading on the emulator.

Not yet run on hardware or in an emulator.
