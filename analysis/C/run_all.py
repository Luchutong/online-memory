"""Run from repository root after python scripts/check.py --merge."""
import csv
import hashlib
import json
import platform
import subprocess
import sys
from importlib.metadata import version
import model
from model import ROOT, HERE, TAB, read
import describe
import crosscheck
import plots
import video_model


def result_table(summary, vsummary):
    cmd = 'python scripts/check.py --merge && python analysis/C/run_all.py'
    entries = {
        'S01': ('13 个来源层','全期，记录行','精标社交 2063 行中纳入 1932 行；扩容视频 5750 条、脱敏弹幕 759,670 条、热榜候选 1488 条','全端与分端不可叠加；扩容层与精标层口径不同'),
        'S04': ('1343 条精标 + 5750 条扩容视频','相对逝世日期，发布条数','精标生前 225，严格逝后 1057；扩容视频生前 893，严格逝后 4653，日期待核 100','发布日不等于原录制日，时间段不等长'),
        'S05': ('540 条精标 + 450 个弹幕 XML','共同 8 人字段缺测率；弹幕 XML 覆盖与截断','B 站 171 条点赞全缺；450 个 XML 全部成功，实取/平台报告 13.79%','缺失不可当作零；XML 仅返回近端弹幕，截断明显'),
        'S07': ('29 人 1057 条精标 + 30 人 5750 条扩容视频','严格逝后，条','共同 8 人合计 424 条，张雪峰 42 条中 18 条标为复用；扩容视频逝后占比见底表','抽样配额及覆盖平台不同，非热度排名'),
        'R06': ('6 个月，184 天','两年 5–7 月，每万条，次/日','6 月微博 9.07 降至 1.37，百科中位数 88 升至 537.5；B 站同期月发布与播放见 R06_video.csv','两年 6 月均低于各自 5 月，不能据此归因于高考'),
        'R09': ('百科 41 人留出 10 人；B 站 5750 条视频 30 人 5 折','第 31–90 天 MAE 次/日；log1p 播放量 MAE',
                '百科：岭回归 %.2f，随机森林 %.2f，中位数 %.2f；视频：仅发布时特征 %.2f/%.2f/%.2f，加入上线天数 %.2f/%.2f/%.2f'%(
                    tuple(r['MAE'] for r in summary[:3])+tuple(r['MAE_log'] for r in vsummary if r['spec']=='post_only')+tuple(r['MAE_log'] for r in vsummary if r['spec']=='with_video_age')),
                '去掉金庸后两种回归的排序逆转；视频模型仅发布时特征时不优于中位数，累计播放量受视频年龄影响')}
    rows = list(read(HERE/'results.csv'))
    assert {r['figure_id'] for r in rows}==set(entries)
    for r in rows:
        r.update(zip(['sample_size','window_and_unit','key_result','limitations'], entries[r['figure_id']]))
        r['reproduce_command']=cmd
        assert (HERE/r['table_file']).exists() and (HERE/r['figure_file']).exists()
    with (HERE/'results.csv').open('w',encoding='utf8',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    people, roster, views, hits = model.load()
    rows = model.cohort(people,roster,views)
    assert len(views)==109 and len(rows)==41 and sum(r['core'] for r in rows)==16
    summary = model.run(rows)
    subprocess.run([sys.executable,str(HERE/'predict.py')],check=True)
    describe.sources()
    describe.social(roster)
    describe.extended(roster)
    vsummary = video_model.main()
    valid = describe.monthly(views,hits)
    crosscheck.crosscheck(people,views,hits,valid,rows)
    people_table = list(read(TAB/'S07.csv'))
    assert sum(int(r['total']) for r in people_table)==1343
    assert sum(int(r['post_n'] or 0) for r in people_table)==1057
    assert sum(int(r['post_n']) for r in people_table if r['common8']=='1')==424
    assert all(int(r['total'])==sum(int(r[k]) for k in ('accepted','review','excluded')) for r in read(TAB/'S01.csv'))
    plots.render()
    result_table(summary, vsummary)
    packages = {s.split('==')[0]:version(s.split('==')[0]) for s in (HERE/'requirements.txt').read_text().splitlines()}
    inputs = ['scratch/accepted.csv','scratch/social_accepted.csv','data/meta/people.csv',
              'data/meta/focus_roster.csv','data/meta/coverage.csv',
              'data/clean/bilibili_videos_A.csv','data/clean/bilibili_videos_B.csv','data/clean/bilibili_videos_C.csv',
              'data/clean/bilibili_danmaku_summary_A.csv','data/clean/bilibili_danmaku_summary_B.csv',
              'data/clean/bilibili_danmaku_summary_C.csv','data/clean/youth_hot_candidates.csv']
    meta = dict(data_base='12f4d4a', reference='0406965',seed=model.SEED,python=platform.python_version(),
                packages=packages,font=plots.font,features=model.FEATURES,alpha=10,n_estimators=300,
                split='sorted IDs, default_rng(42), first 10 holdout, remaining 31 train with LOO',
                sha256={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in inputs})
    (HERE/'run_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
