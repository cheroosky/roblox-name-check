import json, threading, unittest, urllib.error, urllib.request
from unittest.mock import patch
import roblox_name_check as r


class Likeness(unittest.TestCase):
    def test_same_name(self):
        for other in ('kick for superstars', '[🎄 UPD] Kick For Superstars! ⚽', 'KickForSuperstars', 'Kick for Superstar', 'Kíck for Superstars'):
            self.assertEqual(r.likeness('Kick for Superstars', other), 1, other)
    def test_close(self):
        for other in ('Kick For Superstarz', 'Kick a Superstar', 'Kicks For Superstars 2'):
            self.assertTrue(.8 <= r.likeness('Kick for Superstars', other) < 1, (other, r.likeness('Kick for Superstars', other)))
    def test_different(self):
        for other in ('Grow a Garden', 'Street Ragdoll Soccer', 'Kick For Soccer Cards', '🎃🎃'):
            self.assertLess(r.likeness('Kick for Superstars', other), .8, other)
    def test_name_that_is_only_a_tag(self): self.assertEqual(r.words('[DOORS]'), ['doors'])
    def test_other_alphabets(self): self.assertEqual(r.likeness('サッカー', 'サッカー ⚽'), 1)


class Check(unittest.TestCase):
    def fake(self, names):
        def get(url):
            if url.startswith(r.GAMES):
                return {'data': [{'id': int(i), 'playing': 5, 'visits': int(i) * 100, 'creator': {'name': 'x'}} for i in url.split('=')[1].split(',')]}
            return {'searchResults': [{'contentGroupType': 'Game', 'contents': [{'universeId': i, 'rootPlaceId': i, 'name': n}]} for i, n in enumerate(names, 1)]}
        return patch.object(r, 'get', get)
    def level(self, name, names, **k):
        with self.fake(names): return r.check(name, **k)
    def test_used(self):
        d = self.level('Cool Game', ['Cool Game', 'COOL GAME!!']); self.assertEqual(d['level'], 'used'); self.assertIn('2 games', d['verdict']); self.assertIn('200', d['verdict'])
    def test_own_game_left_out(self): self.assertEqual(self.level('Cool Game', ['Cool Game'], mine='1')['level'], 'clear')
    def test_clear_does_not_promise_the_name_is_free(self):
        d = self.level('Zebra Bakery & Co', ['Tank War']); self.assertEqual(d['level'], 'clear'); self.assertIn('this check can see', d['verdict'])
        self.assertTrue(d['search'].endswith('Keyword=Zebra%20Bakery%20%26%20Co'))
    def test_bad_names(self):
        for bad in ('', '!!!', 'x' * 51):
            with self.assertRaises(ValueError): r.check(bad)


class Page(unittest.TestCase):
    def setUp(self):
        self.s = r.ThreadingHTTPServer(('127.0.0.1', 0), r.Handler); threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.s.server_address[1]}'
    def tearDown(self): self.s.shutdown(); self.s.server_close()
    def test_page_and_error(self):
        self.assertIn(b'Roblox Name Check', urllib.request.urlopen(self.url).read())
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url + '/check?q=!!')
        self.assertEqual(e.exception.code, 400); self.assertIn('letters', json.load(e.exception)['error']); e.exception.close()
    def test_other_sites_blocked(self):
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(self.url, headers={'Host': 'evil.example'}))
        self.assertEqual(e.exception.code, 403); e.exception.close()


if __name__ == '__main__': unittest.main()
