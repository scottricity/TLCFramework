-- TLCFramework configuration. Edit, then use Mods > General > Reload Mods (or Ctrl+End).
return {
    MenuKey        = "F10",      -- the game uses F1-F8. "auto": any of AutoKeys the game does not use.
    AutoKeys       = { "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10" }, -- F11/F12: fullscreen/Steam
    PauseMenuLabel = "Mods",     -- entry in the pause menu, below Options; false to leave it out
    SaveButtonLabel = "Save Backup", -- the game's hidden save button in the pause menu: choose a backup slot from anywhere; false keeps it hidden. Needs PauseMenuLabel
    WindowWidth    = 1344,       -- same size as the game's Options window (70% of 1920x1080)
    WindowHeight   = 756,
    RowHeight      = 40,         -- same as the game's own Options rows
    PollMs         = 100,        -- how often hovering and changed values are picked up while the menu is open
    Inspect        = false,      -- true: write inspect.txt on each open (development aid)
}
