# Hotbar Sorter

A Baldur's Gate 3 mod that sorts hotbars into a consistent order with one click: attacks, then common actions, class actions, cantrips, and spells by level. It reads the order from the game's own data (spell levels, action costs, the class that granted each action, item types and rarity), so it works for every class, multiclass, and modded spells.

Open the **Mod Configuration Menu**, find **Hotbar Sorter**, and click **Sort current character** or **Sort all characters**. Sort all characters also sorts companions and hirelings who wait in camp.

The sort lays groups out on the hotbar's grid. Each group starts at the top of a new column while the bar has free cells, so cantrips and each spell level stay in their own columns at 2, 3, or 4 rows. It works with the default hotbar and with [Better Hotbar 2](https://www.nexusmods.com/baldursgate3/mods/2417).

## Install

You need:

- [Baldur's Gate 3 Script Extender](https://github.com/Norbyte/bg3se) v33 or newer
- [Mod Configuration Menu](https://www.nexusmods.com/baldursgate3/mods/9162) 1.43 or newer

To install with [BG3 Mod Manager](https://github.com/LaughingLeader/BG3ModManager):

1. Download `HotbarSorter-v<version>.zip` from [Nexus Mods](https://www.nexusmods.com/baldursgate3/mods/27039) or the [releases page](../../releases).
2. In BG3 Mod Manager, select **File** > **Import Mod**, and choose the zip.
3. Drag **Hotbar Sorter** into the active mods, below Mod Configuration Menu.
4. Select **Save Load Order to File**, then **Export Order to Game**.

To install by hand, put `HotbarSorter.pak` in `%LOCALAPPDATA%\Larian Studios\Baldur's Gate 3\Mods` and turn the mod on in the game's mod manager.

## Sort a hotbar

1. Make a manual save. Undo works only until you load a save or quit.
2. Open the **Mod Configuration Menu** and select **Hotbar Sorter**.
3. Click **Sort current character** or **Sort all characters**. The button shows what it sorted.
4. To put the slots back, click **Undo last sort**.

## Sort with a hotkey

Each action has a hotkey, unbound until you set it. To set one, open MCM's **Configure hotkeys** page, or click **[Manage HS hotkeys]** at the top of the Hotbar Sorter page. A hotkey shows its result in a short notification.

If the hotbar looks unchanged after a sort, save and load that save.

## Sort order

The mod sorts the slots inside each bar. It never moves a slot to another bar, and it never adds or removes one.

The **Common** and **Class** bars use one order, from left to right:

1. Weapon attacks: melee main hand, melee off hand, ranged main hand, ranged off hand, unarmed.
2. Weapon actions, such as Topple and Piercing Shot. Melee actions come before ranged ones.
3. Common actions: Jump, Dash, Disengage, Hide, Shove, Help, Throw, Improvised Weapon, Dip.
4. Class actions that are not spells, one group per class in the order you took the classes. Inside a class: plain actions first, then actions that spend a class resource (Ki, Rage, Bardic Inspiration, Sorcery Points), grouped by resource, then actions that spend spell slots, such as Divine Smite.
5. Cantrips, then spells by level. Inside a level: damage, control, debuff, summon, buff, healing, utility.
6. Racial actions.
7. Illithid powers.
8. Feat actions.
9. Actions and spells from equipment.
10. Temporary actions: story spells, free recasts, and shapeshift actions.
11. Toggled passives: Non-Lethal Attacks, other toggles, then Metamagic.
12. Items, in the same order as the Items bar.

Inside each group, actions come before bonus actions, then reactions, then the rest, and ties go by name.

The **Items** bar order is healing potions, other potions, elixirs, coatings, scrolls, grenades, other throwables, arrows, then food and drink. Rarer and more valuable items come first. Scrolls go by spell level, lowest first, like the spell bar.

The **Passives** bar order is Non-Lethal Attacks, other toggles, then Metamagic.

The **Custom** bar holds your own arrangement, so the mod leaves it alone unless you turn it on.

## Settings

| Setting                 | Default                          | What it does                                                                                    |
| ----------------------- | -------------------------------- | ----------------------------------------------------------------------------------------------- |
| Hotkeys                 | Unbound                          | One for each action. Set them on MCM's Configure hotkeys page.                                  |
| Hotbar rows             | Auto                             | Auto reads each character's row count. Pick 2, 3, or 4 rows if the sorted hotbar looks shifted. |
| Group spacing           | Start each group on a new column | Packing puts every group right after the previous one.                                          |
| Multiclass spells       | By spell level                   | By class, then spell level, keeps each class's cantrips and spells together.                    |
| Include camp companions | On                               | Sort all characters also sorts recruited companions and hirelings in camp.                      |
| Common bar              | On                               | Sort the Common bar.                                                                            |
| Class bar               | On                               | Sort the Class bar.                                                                             |
| Items bar               | On                               | Sort the Items bar.                                                                             |
| Passives bar            | On                               | Sort the Passives bar.                                                                          |
| Custom bar              | Off                              | Sort the Custom bar.                                                                            |

## Console

The Script Extender console has the same actions, which help when you report a problem. Type them in the server context:

```text
!hbsort preview         print the new order for your character, changing nothing
!hbsort current         sort your character
!hbsort all             sort the party and camp
!hbsort undo            undo the last sort
```

## Known limits

- The mod sorts only the keyboard and mouse hotbar. Controller layouts keep their order.
- A bar that holds more slots than its rows and columns can show is packed, and the extra slots scroll as they do in the game.
- In multiplayer, Sort all characters skips characters that another player controls.
- Undo keeps the last sort of each player until you load a save or quit.

## Build from source

The build needs [uv](https://docs.astral.sh/uv/) and the .NET 8 runtime, because it packs the mod with [LSLib](https://github.com/Norbyte/lslib).

```sh
make check   # install pinned tools, then format check, lint and tests
make pak     # build dist/HotbarSorter.pak and dist/HotbarSorter-v<version>.zip
```

[AGENTS.md](AGENTS.md) covers how the code fits together and how to change it.

## License

[MIT](LICENSE).
