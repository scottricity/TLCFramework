// cart.js - engine for cartridges that run on the PECO terminals of The Last Caretaker. Documented in framework/CARTRIDGES.md.
// The build tool puts it into the cartridge's page ahead of the game's own script. The same page also runs in an ordinary browser.
//
// The terminal only reports that a button was pressed, never that it is held or let go. Design for presses: "keep going that way until
// told otherwise" works, "hold to run" does not.
var Cart = (function () {
    'use strict';
    var BUTTONS = ['left', 'right', 'up', 'down', 'select', 'special1', 'special2', 'special3', 'prev', 'next'];
    var KEYS = { ArrowLeft: 'left', KeyA: 'left', ArrowRight: 'right', KeyD: 'right', ArrowUp: 'up', KeyW: 'up', ArrowDown: 'down', KeyS: 'down',
        Enter: 'select', Space: 'select', KeyX: 'special1', KeyY: 'special2', KeyC: 'special3', KeyQ: 'prev', KeyE: 'next' };
    var TEST = window.CART_TEST || null;             // set by a test before this script runs: nothing moves until Cart.step() is called
    var Cart = { width: 320, height: 200, fps: 60, ticks: 0, saved: {}, muted: false, log: [] };
    var game = null, screen = null, ctx = null, view = null, out = null, overlay = null, scale = 1;

    // Input ---------------------------------------------------------------------------------------------------------------------------
    var queue = [], now = {}, bridged = false;
    function press(b, fromHost) {
        if (fromHost) bridged = true; else if (bridged) return;      // if the terminal passes the key on as well, count it once
        queue.push(b);
        wake();
    }
    BUTTONS.forEach(function (b) { window['nav' + b[0].toUpperCase() + b.slice(1)] = function () { press(b, true); }; });
    window.navAny = window.navBack = function () { };                // Back closes the cartridge; the terminal does that itself
    document.addEventListener('keydown', function (e) {
        var b = KEYS[e.code];
        if (!b) return;
        e.preventDefault();
        if (!e.repeat) press(b, false);
    });
    Cart.pressed = function (b) { return !!now[b]; };                // pressed since the last tick?
    Cart.anyPressed = function () { for (var k in now) return true; return false; };

    // Saving --------------------------------------------------------------------------------------------------------------------------
    // One text value in the player's save game. Hex, so no quote or line break can upset the way there and back.
    var KEY = 'cartSave', ready = false;
    function pack(o) { return Array.from(new TextEncoder().encode(JSON.stringify(o)), function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join(''); }
    function unpack(s) {
        try { return JSON.parse(new TextDecoder().decode(new Uint8Array((s.match(/../g) || []).map(function (h) { return parseInt(h, 16); })))) || {}; }
        catch (e) { return {}; }
    }
    window.setValue = function (key, value) { if (String(key).slice(-KEY.length) === KEY && value) Cart.saved = unpack(String(value)); };
    window.setBindingText = window.setLocalizationText = window.setLocale = function () { };
    Cart.save = function (o) {
        if (o) Cart.saved = o;
        var s = pack(Cart.saved), v = window.ue && window.ue.voyage;
        if (v && v.onstringvaluechanged) v.onstringvaluechanged(KEY, s);
        else try { localStorage.setItem(KEY + ':' + document.title, s); } catch (e) { }
    };
    // Tells the terminal that something happened. Names listed under "sounds" in cartridge.json play that sound of the game.
    Cart.notify = function (event, value) {
        var v = window.ue && window.ue.voyage;
        if (v && v.ongameevent) v.ongameevent(event, +value || 0);
    };
    window.onValuesReady = function () { if (!ready) { ready = true; boot(); } };
    function handshake() {                                           // the saved value arrives some time after we say that the page is ready
        var waited = 0;
        (function probe() {
            var v = window.ue && window.ue.voyage;
            if (ready) return;
            if (v && v.pageready) { v.pageready(); setTimeout(window.onValuesReady, 3000); return; }
            if ((waited += 50) < 1000 && location.protocol === 'file:') { setTimeout(probe, 50); return; }
            try { window.setValue(KEY, localStorage.getItem(KEY + ':' + document.title)); } catch (e) { }
            window.onValuesReady();
        })();
    }

    // Drawing -------------------------------------------------------------------------------------------------------------------------
    function canvas(w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
    // A picture from text: one letter per pixel, "." or a space is see-through, colours = { letter: '#rrggbb' }
    Cart.sprite = function (rows, colours) {
        var w = rows[0].length, h = rows.length, c = canvas(w, h), g = c.getContext('2d');
        rows.forEach(function (r, y) {
            if (r.length !== w) throw new Error('sprite row ' + (y + 1) + ' has ' + r.length + ' pixels, the first has ' + w);
            for (var x = 0; x < w; x++) {
                var k = r[x];
                if (k === '.' || k === ' ') continue;
                if (!colours[k]) throw new Error('sprite uses "' + k + '", which has no colour');
                g.fillStyle = colours[k]; g.fillRect(x, y, 1, 1);
            }
        });
        return { width: w, height: h, image: c, made: {} };
    };
    function variant(s, flipX, flipY, tint) {                        // turned or single-coloured copies are made once and kept
        var key = (flipX ? 'x' : '') + (flipY ? 'y' : '') + (tint || '');
        if (!key) return s.image;
        if (!s.made[key]) {
            var c = s.made[key] = canvas(s.width, s.height), g = c.getContext('2d');
            g.translate(flipX ? s.width : 0, flipY ? s.height : 0); g.scale(flipX ? -1 : 1, flipY ? -1 : 1); g.drawImage(s.image, 0, 0);
            if (tint) { g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-in'; g.fillStyle = tint; g.fillRect(0, 0, s.width, s.height); }
        }
        return s.made[key];
    }
    // Something that is drawn once and shown often, such as a level
    Cart.picture = function (w, h, paint) {
        var c = canvas(w, h), g = c.getContext('2d');
        paint(pen(g));
        return { width: w, height: h, image: c, made: {} };
    };

    // 5 x 7 letters, five columns each, lowest bit on top
    var FONT = {};
    (function () {
        var set = { '0': '3e5149453e', '1': '00427f4000', '2': '4261514946', '3': '2241494936', '4': '1814127f10', '5': '2745454539', '6': '3c4a494930', '7': '0171090503', '8': '3649494936', '9': '064949291e',
            A: '7e1111117e', B: '7f49494936', C: '3e41414122', D: '7f4141221c', E: '7f49494941', F: '7f09090901', G: '3e4149497a', H: '7f0808087f', I: '00417f4100', J: '2040413f01', K: '7f08142241', L: '7f40404040',
            M: '7f020c027f', N: '7f0408107f', O: '3e4141413e', P: '7f09090906', Q: '3e4151215e', R: '7f09192946', S: '4649494931', T: '01017f0101', U: '3f4040403f', V: '1f2040201f', W: '3f4038403f', X: '6314081463',
            Y: '0708700807', Z: '6151494543', ' ': '0000000000', '!': '00005f0000', '"': '0007000700', '#': '147f147f14', '%': '2313086462', "'": '0000070000', '(': '001c224100', ')': '0041221c00', '*': '2a1c7f1c2a',
            '+': '08083e0808', ',': '0050300000', '-': '0808080808', '.': '0060600000', '/': '2010080402', ':': '0036360000', ';': '0056360000', '<': '0008142241', '=': '1414141414', '>': '4122140800', '?': '0201510906', '&': '3649552250' };
        for (var k in set) FONT[k] = set[k].match(/../g).map(function (h) { return parseInt(h, 16); });
    })();
    var letters = {};
    function letter(ch, colour) {
        var key = ch + colour;
        if (!letters[key]) {
            var c = letters[key] = canvas(5, 7), g = c.getContext('2d'), f = FONT[ch] || FONT['?'];
            g.fillStyle = colour;
            for (var x = 0; x < 5; x++) for (var y = 0; y < 7; y++) if (f[x] >> y & 1) g.fillRect(x, y, 1, 1);
        }
        return letters[key];
    }
    function pen(g) {
        g.imageSmoothingEnabled = false;
        var p = {
            context: g,
            clear: function (colour) { g.fillStyle = colour || '#000'; g.fillRect(0, 0, g.canvas.width, g.canvas.height); },
            rect: function (x, y, w, h, colour) { g.fillStyle = colour; g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h)); },
            box: function (x, y, w, h, colour) { p.rect(x, y, w, 1, colour); p.rect(x, y + h - 1, w, 1, colour); p.rect(x, y, 1, h, colour); p.rect(x + w - 1, y, 1, h, colour); },
            // how: { flipX, flipY, tint: '#rrggbb' (one colour), scale: 2, centre: true (x, y is the middle) }
            sprite: function (s, x, y, how) {
                how = how || {};
                var k = how.scale || 1, w = s.width * k, h = s.height * k;
                if (how.centre) { x -= w / 2; y -= h / 2; }
                g.drawImage(variant(s, how.flipX, how.flipY, how.tint), Math.round(x), Math.round(y), w, h);
            },
            // how: { align: 'left' | 'centre' | 'right', scale: 2, shadow: '#rrggbb' }. Letters are 5 x 7 with one pixel between them.
            text: function (t, x, y, colour, how) {
                how = how || {}; t = String(t).toUpperCase();
                var k = how.scale || 1, w = p.measure(t, k);
                x = Math.round(how.align === 'centre' ? x - w / 2 : how.align === 'right' ? x - w : x); y = Math.round(y);
                if (how.shadow) p.text(t, x + k, y + k, how.shadow, { scale: k });
                for (var i = 0; i < t.length; i++) if (t[i] !== ' ') g.drawImage(letter(t[i], colour || '#fff'), x + i * 6 * k, y, 5 * k, 7 * k);
            },
            measure: function (t, k) { return (String(t).length * 6 - 1) * (k || 1); },
            fade: function (amount, fn) { var a = g.globalAlpha; g.globalAlpha = a * amount; fn(p); g.globalAlpha = a; }
        };
        return p;
    }
    // The picture is painted small and enlarged by a whole number, so every pixel stays square; scanlines and dark corners go on top
    function resize() {
        scale = Math.max(1, Math.floor(Math.min(window.innerWidth / Cart.width, window.innerHeight / Cart.height)));
        view.width = Cart.width * scale; view.height = Cart.height * scale;
        out = view.getContext('2d'); out.imageSmoothingEnabled = false;
        overlay = null;
        if (game.crt === false || scale < 2) return;
        overlay = canvas(view.width, view.height);
        var g = overlay.getContext('2d'), line = Math.max(1, Math.floor(scale / 3));
        g.fillStyle = 'rgba(0,0,0,0.22)';
        for (var y = scale - line; y < overlay.height; y += scale) g.fillRect(0, y, overlay.width, line);
        var r = g.createRadialGradient(overlay.width / 2, overlay.height / 2, overlay.height * 0.45, overlay.width / 2, overlay.height / 2, overlay.width * 0.72);
        r.addColorStop(0, 'rgba(0,0,0,0)'); r.addColorStop(1, 'rgba(0,0,0,0.45)');
        g.fillStyle = r; g.fillRect(0, 0, overlay.width, overlay.height);
    }

    // Sound ---------------------------------------------------------------------------------------------------------------------------
    // Notes are text: "C4:2 E4 -:2 F#4:4". A name with its octave, "-" is silence, ":n" is the length in steps (1 if left out).
    // Cart.sounds({ coin: { wave: 'square', step: 0.05, notes: 'E5 B5:2', volume: 0.2, slide: 0 } })    waves: square, triangle, sawtooth, noise
    var audio = null, bank = {}, hiss = null, playing = null;
    var SEMI = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
    function parse(text) {
        return text.trim().split(/\s+/).map(function (t) {
            var m = /^(?:([A-G])(#?)(\d)|-)(?::(\d+))?$/.exec(t);
            if (!m) throw new Error('not a note: ' + t);
            return { hz: m[1] ? 440 * Math.pow(2, (SEMI[m[1]] + (m[2] ? 1 : 0) + 12 * (+m[3] + 1) - 69) / 12) : 0, steps: +(m[4] || 1) };
        });
    }
    function wake() {
        if (TEST || Cart.muted) return;
        try {
            if (!audio) audio = new (window.AudioContext || window.webkitAudioContext)();
            if (audio.state === 'suspended') audio.resume().catch(function () { });
        } catch (e) { }
    }
    function tone(s, hz, at, length) {
        var g = audio.createGain(), o, v = s.volume === undefined ? 0.15 : s.volume;
        if (s.wave === 'noise') {
            if (!hiss) {
                hiss = audio.createBuffer(1, audio.sampleRate, audio.sampleRate);
                var d = hiss.getChannelData(0); for (var i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
            }
            o = audio.createBufferSource(); o.buffer = hiss; o.loop = true; o.playbackRate.value = hz / 880;
        } else {
            o = audio.createOscillator(); o.type = s.wave || 'square'; o.frequency.setValueAtTime(hz, at);
            if (s.slide) o.frequency.exponentialRampToValueAtTime(Math.max(20, hz * Math.pow(2, s.slide / 12)), at + length);
        }
        g.gain.setValueAtTime(v, at); g.gain.setValueAtTime(v, at + length * 0.6); g.gain.linearRampToValueAtTime(0.0001, at + length);
        o.connect(g); g.connect(audio.destination); o.start(at); o.stop(at + length + 0.01);
    }
    function schedule(s, at) {
        s.parsed.forEach(function (n) { var l = n.steps * (s.step || 0.08); if (n.hz) tone(s, n.hz, at, l); at += l; });
        return at;
    }
    Cart.sounds = function (list) { for (var k in list) { bank[k] = list[k]; bank[k].parsed = parse(list[k].notes); } };
    Cart.play = function (name) {
        if (!bank[name]) throw new Error('no sound called ' + name);
        if (TEST) { Cart.log.push(name); return; }
        if (!Cart.muted && audio && audio.state === 'running') schedule(bank[name], audio.currentTime);
    };
    // Repeats { step: 0.14, voices: [{ wave, volume, notes }, ...] } until another tune, or nothing, is asked for
    Cart.music = function (tune) {
        if (tune === (playing && playing.tune)) return;
        playing = tune ? { tune: tune, voices: tune.voices.map(function (v) { return { sound: v, notes: parse(v.notes), i: 0, at: 0 }; }) } : null;
    };
    Cart.tempo = 1;                                                  // 1.5 plays music half as fast again
    function feed() {
        if (!playing || Cart.muted || !audio || audio.state !== 'running') return;
        playing.voices.forEach(function (v) {
            if (v.at < audio.currentTime) v.at = audio.currentTime + 0.03;
            while (v.at < audio.currentTime + 0.12) {
                var n = v.notes[v.i], l = n.steps * playing.tune.step / Cart.tempo;
                if (n.hz) tone(v.sound, n.hz, v.at, l * 0.9);
                v.at += l; v.i = (v.i + 1) % v.notes.length;
            }
        });
    }

    // Chance --------------------------------------------------------------------------------------------------------------------------
    // rnd() -> 0..1, rnd(6) -> 0..5, rnd(list) -> one of it. The same seed gives the same row of numbers.
    Cart.random = function (seed) {
        var s = (seed >>> 0) || 0x9E3779B9;
        return function (n) {
            s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0;
            var r = s / 4294967296;
            return n === undefined ? r : typeof n === 'number' ? Math.floor(r * n) : n[Math.floor(r * n.length)];
        };
    };

    // Running -------------------------------------------------------------------------------------------------------------------------
    // Cart.run({ width: 320, height: 200, crt: true, start: fn(), tick: fn(), draw: fn(pen) }). tick runs 60 times a second whatever the frame rate.
    Cart.run = function (g) {
        game = g;
        Cart.width = g.width || 320; Cart.height = g.height || 200; Cart.fps = g.fps || 60;
        if (document.readyState === 'complete') handshake(); else window.addEventListener('load', handshake);
    };
    function tick() {
        now = {};
        queue.splice(0).forEach(function (b) { now[b] = true; });
        Cart.ticks++;
        game.tick();
    }
    function draw() {
        game.draw(ctx);
        out.drawImage(screen, 0, 0, view.width, view.height);
        if (overlay) out.drawImage(overlay, 0, 0);
    }
    function failed(e) {                                             // show it: there is no console on a terminal
        game = null;
        console.error(e);
        if (TEST) throw e;
        document.body.textContent = 'CARTRIDGE ERROR: ' + (e && e.message || e);
        document.body.style.cssText = 'background:#000;color:#f66;font:16px monospace;padding:20px';
    }
    function boot() {
        try {
            screen = canvas(Cart.width, Cart.height); ctx = pen(screen.getContext('2d'));
            view = document.getElementById('screen'); resize(); window.addEventListener('resize', resize);
            if (game.start) game.start();
        } catch (e) { failed(e); return; }
        if (TEST) { Cart.booted = true; return; }
        var last = performance.now(), owed = 0;
        (function frame() {
            if (!game) return;
            requestAnimationFrame(frame);
            var t = performance.now();
            owed = Math.min(owed + (t - last) * Cart.fps / 1000, 6); last = t;      // after a pause go on, do not catch up
            try { while (owed >= 1) { owed--; tick(); } draw(); feed(); } catch (e) { failed(e); }
        })();
    }
    // For tests: one tick with these buttons pressed, and the picture if wanted
    Cart.step = function (buttons, withPicture) { (buttons || []).forEach(function (b) { press(b, true); }); tick(); if (withPicture) draw(); };
    return Cart;
})();
