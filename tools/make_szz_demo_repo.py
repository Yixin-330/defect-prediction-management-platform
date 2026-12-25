# [AI生成-人工修改] 来源：AI 生成初稿
"""生成一个用于前端演示的本地 git 仓库（含修复提交，SZZ 可标注出正样本）。

test-warehouse 只有 5 个提交且提交信息不含 fix/bug 等关键词，SZZ 标不出正样本，
在「数据集与清洗」页会得到 trainable=false（正常边界提示，不是故障）。
需要走通「生成数据集 → 训练 → 我的训练模型预测」完整链路时，用本脚本生成演示仓库：

    python tools/make_szz_demo_repo.py

生成目录：<项目根>/demo_repos/szz-demo（25 个提交：12 个引入缺陷 + 12 个修复提交）
然后在「仓库接入」页填入脚本最后打印的 file:// URL 即可。
"""
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "demo_repos" / "szz-demo"


def _git(repo, *args, env=None):
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 失败: {done.stderr}")
    return done.stdout.strip()


def main():
    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)
    _git(TARGET, "init", "-b", "main")
    _git(TARGET, "config", "user.name", "Demo Developer")
    _git(TARGET, "config", "user.email", "demo@example.com")
    _git(TARGET, "config", "commit.gpgsign", "false")

    base = datetime(2024, 1, 1, 9, 0, 0, tzinfo=timezone.utc)

    def commit(files, message, day_index):
        for name, content in files.items():
            path = TARGET / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        _git(TARGET, "add", "-A")
        stamp = (base + timedelta(days=day_index)).isoformat()
        env = {**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
        _git(TARGET, "commit", "-m", message, env=env)

    commit({"README.md": "# szz-demo\n\n用于演示 SZZ 数据集生成与训练的示例仓库。\n"}, "init: add README", 0)
    for i in range(12):
        commit(
            {f"modules/mod{i}.py": f"def compute_{i}(x):\n    return x + {i}\n\n\ndef label_{i}():\n    return 'module-{i}'\n"},
            f"feat: add module {i}", i * 2 + 1,
        )
        commit(
            {f"modules/mod{i}.py": f"def compute_{i}(x):\n    return x + {i + 1}\n\n\ndef label_{i}():\n    return 'module-{i}'\n"},
            f"fix: wrong offset in compute_{i} (#{i + 1})", i * 2 + 2,
        )

    url = TARGET.as_uri()
    print(f"演示仓库已生成: {TARGET}")
    print(f"提交数: {_git(TARGET, 'rev-list', '--count', 'HEAD')}")
    print("仓库接入 URL（复制到「仓库接入」页的仓库地址输入框）:")
    print(url)


if __name__ == "__main__":
    main()
