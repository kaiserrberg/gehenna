# gehenna

A port to [Syndrom](https://syndrom.aperturesyndicate.com) of the engine that id Software released under the GNU GPL v2. The game data comes from [Freedoom](https://freedoom.github.io), not from the original game. Not affiliated with id Software or ZeniMax.

## State

The engine plays the maps of Freedoom. The play code is checked against the original C code: both get the same orders, and the player, the random numbers and every object are compared after each tic. The recorded games inside the data and random games on all 68 maps come out identical.

- Works: the software renderer with the status bar, walking and shooting, monsters, weapons, items and damage, doors, lifts, moving floors and ceilings, stairs, teleports, lights, switches, exits to the next map, the count between levels and the story screens between episodes, saved games, a small menu of its own, sounds.
- Not here yet: the automap, music, network play, sound from the left or right, the cast of characters after the thirtieth map.
- Only checked by program, not by a person: the mouse in a live window and the sounds by ear.

## Running it

Windows x64 only for now. Put the two folders that are not in this repository next to `src/`:

```
git clone https://github.com/id-Software/DOOM.git original      only needed for the check below
data/freedoom-0.13.0/freedoom1.wad                              from a Freedoom release
```

```
synd run --release -- data/freedoom-0.13.0/freedoom1.wad E1M1   a map of a WAD
synd run                                                        a small test map drawn in code
```

Keys: `W` `S` `A` `D` move, the arrows turn, `Shift` runs, `Ctrl` or the left button fires, `Space` or `E` opens, `1`–`7` choose a weapon, `Esc` opens the menu. The mouse turns. Fire or open hurries the screens between levels.

Saved games: six slots in the menu, kept in `saves/`. A saved game holds the orders given since the level began, and loading plays them again, so it takes a moment on a long level, and a version of the port whose rules differ refuses it.

## Checking it

```
synd test
synd build --release
./out/gehenna.exe shot 90 fire data/freedoom-0.13.0/freedoom1.wad E1M1    no window, the picture goes to out/shot.png
./out/gehenna.exe smoke                                                   the window loop, unseen and silent
./out/gehenna.exe soak data/freedoom-0.13.0/freedoom1.wad                 a bot through every map
python tools/reference/build.py                                           the original play code, needs gcc
python tools/reference/compare.py                                         the recorded games
python tools/reference/compare.py random --skill 4 --seed 7               random games on every map
```

## Speed

Against the original C code built with `gcc -O2`, on the same games, without a window (i7-12700KF):

| | port | original |
|---|---|---|
| play code, per tic | 20 us | 11 us |
| drawing the view, per frame | 0.16 ms | 0.08 ms |
| loading a level | 58 ms | 12 ms |
| peak memory | 75 MB | 20 MB |

A tic lasts 28.6 ms, so both are far inside it. The window draws one picture per tic, as the original does.

```
python tools/reference/bench.py             the recorded games
python tools/reference/bench.py random      random games on every map
```

## Code

Each module of `src/` follows a file or a group of files of the original: `r_*` draws, `p_*` plays, `g_*` joins them to the screen. `tools/` turns the tables of the original into `src/` and holds the check against it.

GPL-2.0, see `LICENSE`.
