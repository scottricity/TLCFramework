local Thread = require("gamethread")
Thread.hold() -- nothing runs on the game's thread until this file is done
local Config = require("config")
local Menu   = require("menu")
local Loader = require("loader")
local Items  = require("items")
local Badge  = require("badge")
local Selfie = require("selfie")
local Api    = require("api")

require("store").load() -- before the mods: the saved 18+ answer decides which ones may run
Items.start(Menu)
Api.start(Menu, Items) -- Menu.game, .player, .world, .map, .boats, .modules, .storage, .quests, .damage: see framework/API.md
Selfie.start(Menu)
require("general")(Menu)
Badge.start(Menu, Items)
Loader.run(Menu)
Menu.start()
Items.run()
Badge.run()
Selfie.run()
Loader.startGate(Menu)
Menu.log("ready, menu key: %s", Config.MenuKey)
Thread.release(Menu.log) -- keep this last
