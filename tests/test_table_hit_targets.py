"""Check that the table's decorative layers do not block betting buttons."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHROME = shutil.which('google-chrome') or shutil.which('chromium')


@unittest.skipUnless(CHROME, 'Chrome 또는 Chromium이 없어 브라우저 테스트를 건너뜁니다.')
class TableHitTargetTests(unittest.TestCase):
    def test_call_button_receives_pointer_input(self):
        styles = ['src/styles.css', 'src/salon.css', 'src/components/player-hand.css',
                  'src/components/action-panel.css']
        links = ''.join(f'<link rel="stylesheet" href="{(ROOT / path).as_uri()}">' for path in styles)
        buttons = ''.join(f'<button class="action-btn" {"id=call" if label == "콜" else ""}>{label}</button>'
                          for label in ('다이', '체크', '콜', '올인', '뻥', '따당', '쿼터', '하프'))
        html = f'''<!doctype html><html><head>{links}</head><body>
          <section class="game salon"><div class="game-content"><div class="game-main">
          <div class="table-wrap"><div class="table-shadow"></div><section class="felt"></section>
          <div class="hand-controls has-game-controls"><section class="player-hand" style="width:330px;height:230px">내 패</section>
          <div class="hand-action-slot"><div class="actions betting-actions">{buttons}
          <details class="betting-help"><summary>베팅 기준</summary></details></div></div></div></div></div><div></div></div></section>
          <pre id="result"></pre><script>
          const button = document.querySelector('#call');
          button.scrollIntoView({{block: 'center'}});
          const r = button.getBoundingClientRect();
          const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
          let clicked = false;
          button.addEventListener('click', () => clicked = true);
          if (hit) hit.click();
          const buttons = [...document.querySelectorAll('.betting-actions .action-btn')];
          const appearance = element => {{
            const style = getComputedStyle(element);
            return [style.color, style.backgroundColor, style.borderColor, style.opacity, style.filter].join('|');
          }};
          const enabled = buttons.map(appearance);
          buttons.forEach(element => element.disabled = true);
          const disabled = buttons.map(appearance);
          document.querySelector('#result').textContent = JSON.stringify({{
            isButton: hit === button, clicked,
            sameEnabled: new Set(enabled).size === 1,
            sameDisabled: new Set(disabled).size === 1,
            statesDiffer: enabled[0] !== disabled[0]
          }});
          </script></body></html>'''
        with tempfile.TemporaryDirectory() as temp_dir:
            page = Path(temp_dir) / 'table.html'
            page.write_text(html, encoding='utf-8')
            result = subprocess.run([CHROME, '--headless', '--no-sandbox', '--disable-gpu',
                                     '--disable-dev-shm-usage', '--allow-file-access-from-files',
                                     '--window-size=1090,620', '--dump-dom', page.as_uri()],
                                    capture_output=True, text=True, timeout=15, check=True)
        self.assertIn('<pre id="result">' + json.dumps({'isButton': True, 'clicked': True, 'sameEnabled': True,
                                                        'sameDisabled': True, 'statesDiffer': True}, separators=(',', ':'))
                      + '</pre>', result.stdout)


if __name__ == '__main__':
    unittest.main()
