# src/step2_features/calc_kamei14.py
import math
import os

def calc_entropy(file_line_counts):
    total = sum(file_line_counts)
    if total == 0:
        return 0.0
    ent = 0.0
    for lines in file_line_counts:
        if lines > 0:
            p = lines / total
            ent -= p * math.log2(p + 1e-8)
    return round(ent, 4)

def extract_features_for_commit(commit, file_stats, file_history, author_history, repo):
    author_name = commit.author.name
    commit_time = commit.committed_datetime
    
    la = sum(stat['insertions'] for stat in file_stats.values())
    ld = sum(stat['deletions'] for stat in file_stats.values())
    nf = len(file_stats)
    
    # 1. 修复 lt (Lines Total)：被修改文件在修改前的总行数
    lt = 0
    if commit.parents:
        parent = commit.parents[0]
        for fname in file_stats.keys():
            try:
                # 从父节点获取该文件的 blob 数据
                blob = parent.tree / fname
                content = blob.data_stream.read().decode('utf-8', errors='ignore')
                # 使用 splitlines 避免最后一行没换行导致的少算
                lt += len(content.splitlines())
            except Exception:
                pass # 如果是新增文件或二进制文件，算作 0

    # 2. 修复 ns (子系统) 和 nd (目录)
    subsystems = set()
    directories = set()
    
    for fname in file_stats.keys():
        # 统计子系统 ns (按第一级目录算，如 src, tests)
        parts = fname.split('/')
        subsystems.add(parts[0] if len(parts) > 1 else 'root')
        
        # 统计目录 nd (按文件所在的完整文件夹路径算，如 src/utils, src/core)
        dir_path = os.path.dirname(fname)
        directories.add(dir_path if dir_path else 'root')
        
    ns = len(subsystems)
    nd = len(directories)
    
    entropy = calc_entropy([stat['insertions'] + stat['deletions'] for stat in file_stats.values()])

    nuc = 0
    ndev = 0
    age = 0.0
    
    for fname in file_stats.keys():
        if fname in file_history:
            nuc += file_history[fname]['nuc']
            ndev = max(ndev, len(file_history[fname]['devs']))
            last_time = file_history[fname]['last_time']
            time_diff = (commit_time - last_time).total_seconds() / (24 * 3600)
            age = max(age, time_diff) 

    # 3. 修复 rexp 和 sexp
    exp = author_history.get(author_name, {}).get('exp', 0)
    
    # REXP: 作者近期的加权经验 (越近权重越大)
    rexp = 0.0
    if author_name in author_history:
        for past_time in author_history[author_name]['times']:
            days_ago = (commit_time - past_time).total_seconds() / (24 * 3600)
            years_ago = days_ago / 365.0
            rexp += 1.0 / (years_ago + 1.0) # 权重公式：1 / (年数 + 1)
            
    # SEXP: 作者在该子系统（目录）下的经验 (累计频次)
    sexp = 0
    if author_name in author_history and 'dir_counts' in author_history[author_name]:
        for current_dir in subsystems: # 注意这里遍历的是 subsystems
            sexp += author_history[author_name]['dir_counts'].get(current_dir, 0)

    msg = commit.message.lower()
    fix = 1 if any(kw in msg for kw in ['fix', 'bug', 'error', 'issue', 'crash']) else 0

    return {
        "ns": ns, "nd": nd, "nf": nf, "entropy": entropy,
        "la": la, "ld": ld, "lt": lt, "fix": fix,
        "ndev": ndev, "age": round(age, 2), "nuc": nuc,
        "exp": exp, "rexp": round(rexp, 2), "sexp": sexp
    }