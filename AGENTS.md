# Agent notes

Hotbar Sorter is a Baldur's Gate 3 Script Extender mod. The [README](README.md) covers what it does for players. This page covers how the code fits together and the rules for changing it.

## Rules

- **The game install and the Windows profile are read-only.** Only read the game folder and `%LOCALAPPDATA%\Larian Studios\Baldur's Gate 3` (in WSL, under `/mnt/<drive>`). Never write, rename, or delete anything there, and never run a tool that might. To use a game file, copy it out and work on the copy. Install builds in the game by hand.
- `ref/` and `artifacts/` are gitignored. Never commit them. `artifacts/` is for local material such as hotbar dumps and screenshots.
- Keep `ref/` read-only (`chmod -R a-w`). Unlock a folder only to add files to it, then lock it again.
- Run `make check` before you commit. Run `make pak` when a change touches `mod/` or `tools/`.

## How the pieces fit

The client only asks. The server sorts:

- `Client/Init.lua` registers the MCM event buttons and hotkeys from one `ACTIONS` table. MCM runs their callbacks only on the client, so each click or key press sends `{ Action = ... }` over the `HotbarSorterRequest` net channel (`Shared/Net.lua`). A button shows the reply with `MCM.EventButton.ShowFeedback`. A hotkey shows it in a short `NotificationManager` notification, which MCM injects like the `MCM` table. The hotkeys are `keybinding_v2` settings with an empty `Key`, so they start unbound. MCM shows them only on its own hotkeys page and still draws their section's header on the mod page, so keep them in a section that has other settings. `tests/test_client.py` checks this.
- `Server/Init.lua` answers the channel and the `!hbsort` console command. It reads the settings with `MCM.Get` through `Shared/Settings.lua`, which falls back to the defaults without MCM. It finds characters with `Server/Characters.lua` and sorts them with `Server/Sorter.lua`.
- `Server/Sorter.lua` sorts the active hotbar container of one character. It plans each keyboard bar (`Controller == 0`) whose index is turned on, writes the new `Slot` values, keeps the old ones for Undo, and calls `entity:Replicate("HotbarContainer")`.
- `Shared/Plan.lua` plans one bar. `Shared/Classify.lua` gives every slot a group `(major, sub)` and sort keys. `Shared/Layout.lua` turns the sorted groups into slots. These three modules change nothing, and the tests cover them in depth.
- `Shared/Facts.lua` turns raw game data into the facts that Classify needs, with a cache per sort. It reads through an adapter: `Server/Game.lua` in the game, and the fixtures in tests. Put every `Ext` call that reads game data in `Server/Game.lua`, so Facts stays testable.

Script Extender caches `Ext.Require` per file and returns the chunk's values, so every module is a `local M = {} ... return M` table.

## Game facts the code relies on

Each fact below was checked against a source. Keep the source in mind when a game patch or a Script Extender update breaks something.

- **The grid fills column by column.** `slot = column * rows + row`. Source: `LSGrid ... Orientation="Vertical"` in the game's `Mods/MainUI/GUI/Pages/HotBar.xaml` (`Game.pak`) and in Better Hotbar 2's XAML.
- **`Bar.Height` is the row count and `Bar.Width` is the visible column count.** The XAML binds `Rows` to `NumberOfBars`, and the shutter's `SetColumnsCommand` sends its width in slots. A real dump has `Height = 4` on every keyboard bar at 4 rows.
- **Keyboard bar indexes:** 0 Common, 1 Class, 2 Items, 3 Passives, 4 Custom.
- **`SpellId.ProgressionSource` is a `ClassDescription` UUID**, not a progression. A subclass description has `ParentGuid` set to its class. `entity.Classes.Classes` lists the classes in the order taken.
- **Stats field types:** `SpellFlags`, `WeaponTypes`, and passive `Properties` come back as lists of names. `UseCosts` is a string, `Level` is a number, and `DisplayName` is a localization handle. The source is `Stats/Generated/Structure/Modifiers.txt`. Read `ItemUseType` and `ObjectCategory` only on `Object` stats, because reading them on weapons logs warnings.
- **Characters:** `DB_Players` is the party. `DB_PartOfTheTeam` is everyone recruited to the party or the camp, including hirelings (`_GLO_Shared_Origins.txt`).
- **Net handlers receive a peer ID.** `Characters.UserId` turns it into a user ID as MCM does. The conversion leaves a user ID unchanged.
- **Common actions** are the game's `CommonPlayerActions` spell set (`Shared.pak`, `SpellSet.txt`). They arrive with `SourceType` `SpellSet`.

The buttons work in the game with Script Extender v33 and MCM 1.43. If **Sort current character** ever answers "No character to sort." while `!hbsort current` works, check the peer-to-user conversion first. If a sorted hotbar does not change until a reload, check the `Replicate("HotbarContainer")` call.

## Versions

- Script Extender: built against [Norbyte/bg3se](https://github.com/Norbyte/bg3se) commit `0beeda86d9dd594ec2246bf62aca5f6154ca087b` (2026-11-25), and tested in the game with SE v33. `Config.json` requires v33, the same as MCM.
- Mod Configuration Menu: 1.43. `meta.lsx` declares it as a dependency with that `Version64`.
- LSLib 1.20.4, StyLua 2.6.0, and selene 0.32.0 are pinned by SHA-256 in `scripts/install-tools.sh`.

## Tools

`make tools` installs the pinned tools into `.tools/`. Two of them have quirks:

- LSLib's `divine` command rejects Linux paths, so `tools/lslib.py` calls `LSLib.dll` through pythonnet on the .NET 8 runtime. LSLib also skips every file under a folder whose name starts with a dot, anywhere in the absolute path, so `tools/pack.py` packs a copy in a temporary folder.
- The selene release build parses only Lua 5.1. The game runs Lua 5.4, but keep the mod to 5.1 syntax: no bitwise operators, no `goto`, no integer division. `bg3se.yml` declares the Script Extender globals.

## Tests and fixtures

`tests/` runs the mod's Lua in Lua 5.4 through lupa, with a fake Script Extender and Osiris in `tests/conftest.py`. The fake serves real game data from `tests/fixtures/`, which `tools/fixtures.py` writes:

- `stats.json`: resolved stats for every spell, passive, and item the tests use. Add a name to `EXTRA` in `tools/fixtures.py` to add it.
- `loca.json`: English names for those stats.
- `classes.json`: every class and subclass description.
- `hotbar.json`: the keyboard and controller bars of a real Sorcerer and Warlock multiclass, trimmed to the fields the mod reads. Item handles are replaced with placeholders. To replace it, dump a hotbar in the server console with `_D(Ext.Entity.Get(Osi.GetHostCharacter()).HotbarContainer)`, save the output as JSON, and pass it to `tools/fixtures.py --dump`.

Regenerate them with `make fixtures`. It needs `ref/game/`, which you fill by copying files from the game and extracting them (see the next section).

Cover a new rule with a test that uses real game data. Check that the test fails without the change.

## Set up `ref/`

`ref/` holds read-only references:

- `ref/bg3se/`: `git clone --depth 1 https://github.com/Norbyte/bg3se.git`.
- `ref/mods/<name>/`: other mods' packages, extracted. MCM and Auto Send Food To Camp show the MCM API. Better Hotbar 2 shows the hotbar XAML. Quality of Life Hotkeys (`AddToWaresHotkey.pak`) shows item classification.
- `ref/game/stats/<pak>/`: every `Stats/Generated/**/*.txt` from `Shared.pak`, `Gustav.pak`, and `GustavX.pak`.
- `ref/game/progressions/<pak>/`: `Progressions.lsx` and `ClassDescriptions.lsx`.
- `ref/game/goals/<pak>/`: the Osiris story goals (`Story/RawFiles/Goals/*.txt`).
- `ref/game/loca/english.loca`: from `Localization/English.pak`.
- `ref/game/ui/HotBar.vanilla.xaml`: from `Game.pak`.

Copy a package into `/tmp` first, then extract the copy with `lslib.read_package` from `tools/lslib.py`.

## Test in the game

CI cannot run the game. After a change to sorting, the net channel, or the hotkeys, check these in the game with a manual save loaded:

1. **Sort current character** sorts the controlled character, and the hotbar updates without a reload.
2. **Sort all characters** sorts the party and a companion in camp.
3. **Undo last sort** restores the previous layout.
4. The layout lines up at 2, 3, and 4 rows, with and without Better Hotbar 2.
5. Each hotkey, once bound in MCM, runs its action and shows a notification.
6. `!hbsort preview` in the server console prints the plan and changes nothing.

## Release

1. Set the new version in `meta.lsx` (both `Version64` values, encoded as `major << 55 | minor << 47 | revision << 31 | build`) and in `pyproject.toml`.
2. Add a `## <version>` section at the top of `CHANGELOG.md`. The release notes come from it.
3. Run `make check`, then commit.
4. Tag the commit `v<version>` and push the tag. `.github/workflows/release.yml` checks the versions, runs the checks, builds the package, and publishes a GitHub release with `HotbarSorter.pak` and `HotbarSorter-v<version>.zip`.
5. Download the release zip into `dist/` (`gh release download v<version> -D dist --clobber`) and upload it to the [Nexus Mods page](https://www.nexusmods.com/baldursgate3/mods/27039) with `uv run python tools/nexus.py upload`. It reads `NEXUS_API_KEY` from the environment or from `.env` (gitignored), and adds the zip as the page's main file. `uv run python tools/nexus.py changelog` posts the version's `CHANGELOG.md` section to the page. `tools/nexus.py check` shows what the API sees.

A version below 1.0.0 is published as a GitHub pre-release.

`tests/test_package.py` fails when the three versions disagree.
