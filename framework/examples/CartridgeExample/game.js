// Lifeboat: the smallest complete cartridge. Copy this folder and change it. Everything Cart offers is in framework/CARTRIDGES.md.
(function () {
    var boat = Cart.sprite(['......w.........', '......ww........', '......www.......', '......wwww......', '......m.........', 'rrrrrrrrrrrrrrrr', '.rrrrrrrrrrrrrr.', '..rrrrrrrrrrrr..'], { w: '#f2f2f2', m: '#9a6b3c', r: '#d9573f' });
    var crate = Cart.sprite(['bbbbbbbb', 'boooooob', 'boboobob', 'boobboob', 'boobboob', 'boboobob', 'boooooob', 'bbbbbbbb'], { b: '#7d4d24', o: '#d99a4e' });
    Cart.sounds({ catch: { wave: 'triangle', step: 0.06, volume: 0.3, notes: 'E5 A5:2' }, lost: { wave: 'square', step: 0.12, volume: 0.12, notes: 'E4 C4 A3:3' } });

    var playing = false, x, way, crates, score, missed, rnd;
    function start() { playing = true; x = 160; way = 0; crates = []; score = missed = 0; rnd = Cart.random(Cart.ticks + 1); }

    Cart.run({
        width: 320, height: 200,
        tick: function () {                                          // 60 times a second
            if (!playing) { if (Cart.pressed('select')) start(); return; }
            if (Cart.pressed('left')) way = -1;                      // presses only: the boat keeps going until told otherwise
            if (Cart.pressed('right')) way = 1;
            if (Cart.pressed('down')) way = 0;
            x = Math.max(12, Math.min(308, x + way * 2));
            if (Cart.ticks % 50 === 0) crates.push({ x: 12 + rnd(296), y: -8 });
            crates = crates.filter(function (c) {
                c.y += 1 + score * 0.03;
                if (c.y > 158 && c.y < 170 && Math.abs(c.x - x) < 16) { score++; Cart.play('catch'); return false; }
                if (c.y < 172) return true;
                missed++; Cart.play('lost');
                return false;
            });
            if (missed >= 3) {
                playing = false;
                Cart.notify('sunk', score);                          // a sound of the game itself, see "sounds" in cartridge.json
                if (score > (Cart.saved.best || 0)) Cart.save({ best: score });
            }
        },
        draw: function (g) {                                         // once per picture
            g.clear('#14202e');
            g.rect(0, 172, 320, 28, '#1f5b7a');
            for (var i = 0; i < 20; i++) g.rect((i * 16 + (Cart.ticks >> 2)) % 320, 172, 8, 1, '#8fd0e8');
            if (playing) {
                crates.forEach(function (c) { g.sprite(crate, c.x, c.y, { centre: true }); });
                g.sprite(boat, x, 168, { centre: true, flipX: way < 0 });
                g.text('CRATES ' + score, 6, 6, '#ffffff'); g.text('LOST ' + missed + ' OF 3', 314, 6, '#ff8a6a', { align: 'right' });
            } else {
                g.text('LIFEBOAT', 160, 50, '#f2f2f2', { align: 'centre', scale: 4, shadow: '#d9573f' });
                g.text('PRESS SELECT', 160, 104, '#ffd65a', { align: 'centre' }); g.text('BEST ' + (Cart.saved.best || 0), 160, 122, '#8fd0e8', { align: 'centre' });
            }
        }
    });
})();
