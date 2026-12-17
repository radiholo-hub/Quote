# 第五批：exam-en/app.js 的 mineWhy 顯示條件加入 (y===114&&n>=11&&n<=34)||，其他不動
import sys, pathlib
f = pathlib.Path(sys.argv[1]) / 'app.js'; s = f.read_text(encoding='utf-8')
OLD = '(y===115&&n>=11&&n<=34)||(y===110&&n>=16&&n<=56)'
NEW = '(y===115&&n>=11&&n<=34)||(y===114&&n>=11&&n<=34)||(y===110&&n>=16&&n<=56)'
assert s.count(OLD) == 1 and '(y===114&&n>=11&&n<=34)' not in s
if sys.argv[2] == 'apply': f.write_text(s.replace(OLD, NEW), encoding='utf-8')
print(sys.argv[2], 'OK')
