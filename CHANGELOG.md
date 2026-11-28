# Changelog

## 0.1.1

- The hotkeys no longer leave an empty Hotkeys section on the mod's page in the Mod Configuration Menu. MCM lists them on its own hotkeys page, and the Sort section now says where: Configure hotkeys, or [Manage HS hotkeys] at the top of the mod's page.

## 0.1.0

- First release. The Mod Configuration Menu gets **Sort current character**, **Sort all characters**, and **Undo last sort** buttons. Sort all characters includes companions and hirelings in camp.
- Each action also has a hotkey, unbound by default. A hotkey shows its result in a short notification.
- Sorts the Common, Class, Items, and Passives bars of the keyboard and mouse hotbar. The Custom bar is off by default.
- Orders slots from the game's data: weapon attacks, weapon actions, common actions, class actions grouped by class and by the resource they spend, cantrips, spells by level and intent, racial actions, Illithid powers, feats, equipment, temporary actions, toggles, and items by kind and rarity.
- Lays groups out on the hotbar grid so that each starts a new column while there is room, at any row count. Works with Better Hotbar 2.
- Adds the `!hbsort` console command: `preview`, `current`, `all`, and `undo`.
