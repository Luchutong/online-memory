"""B 站扩容视频（A/B/C 三组合并）互动量预测：岭回归 + 随机森林 + 训练折中位数基线。

数据：data/clean/bilibili_videos_{A,B,C}.csv（已脱敏，无用户 UID）。
先按 bvid 去重并把跨组共同视频归给唯一人物，再按 person_id 做 GroupKFold，
避免同一人物的视频同时出现在训练折与测试折。
目标：log1p(views)。特征只用发布时即可取得的字段（时长、分区、标题文本、
相对逝世日的发布间隔、人物维度），不使用点赞/弹幕等同期互动量。
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from model import HERE, ROOT, SEED, read, save

CLEAN = ROOT / 'data' / 'clean'
GROUP_ORDER = 'ABC'
N_SPLITS = 5
TOP_TNAME = 12
TOP_TERMS = 15


def load_videos():
    rows = []
    for g in GROUP_ORDER:
        for r in read(f'data/clean/bilibili_videos_{g}.csv'):
            r['_group'] = g
            rows.append(r)
    roster = {r['person_id']: r for r in read('data/meta/focus_roster.csv')}
    return rows, roster


def dedupe(rows, roster):
    """跨组共同视频按标题中姓名首次出现位置归属；并列时按 A<B<C 组序。"""
    by = {}
    for r in rows:
        by.setdefault(r['bvid'], []).append(r)
    kept, dup_rows = [], []
    for bvid, group in by.items():
        if len(group) == 1:
            kept.append(group[0])
            continue
        rank = []
        for r in group:
            name = roster[r['person_id']]['name_zh']
            pos = r['title'].lower().find(name.lower())
            rank.append((pos if pos >= 0 else 10**6, GROUP_ORDER.index(r['_group']), r['person_id']))
        rank.sort()
        owner = rank[0][2]
        keep = next(r for r in group if r['person_id'] == owner)
        kept.append(keep)
        for r in group:
            if r['person_id'] != owner:
                dup_rows.append(dict(bvid=bvid, title=keep['title'], owner_kept=owner,
                                     owner_dropped=r['person_id'], group_dropped=r['_group'],
                                     rule='标题中姓名首次出现更靠前；并列按 A<B<C 组序'))
    return kept, dup_rows


def features(rows, roster):
    tnames = [t for t, _ in Counter(r['tname'] or '(缺失)' for r in rows).most_common(TOP_TNAME)]
    tnames = [t if t != '(缺失)' else '' for t in tnames]
    dims = sorted({roster[r['person_id']]['primary_dimension'] for r in rows})
    x, names = [], []
    for r in rows:
        p = roster[r['person_id']]
        rel = (date.fromisoformat(r['publish_date']) - date.fromisoformat(p['death_date'])).days
        dur = int(r['duration_sec'] or 0)
        title = r['title']
        row = [np.log1p(dur), rel / 365.25, float(rel < 0), np.log1p(abs(rel)),
               len(title), float(any(c.isdigit() for c in title)),
               float('?' in title or '？' in title), float('!' in title or '！' in title),
               float('【' in title or '《' in title), float(':' in title or '：' in title)]
        row += [1.0 if (r['tname'] or '') == t else 0.0 for t in tnames]
        row += [1.0 if r['tname'] == '' else 0.0]
        row += [1.0 if p['primary_dimension'] == d else 0.0 for d in dims]
        x.append(row)
    names = (['log_duration', 'rel_days_per_year', 'published_before_death', 'log_abs_rel_days',
              'title_len', 'title_has_digit', 'title_has_question', 'title_has_exclaim',
              'title_has_bracket', 'title_has_colon']
             + [f'tname::{t or "(缺失)"}' for t in tnames] + ['tname::(空)']
             + [f'dimension::{d}' for d in dims])
    return np.array(x, dtype=float), names


def main():
    from sklearn.model_selection import GroupKFold
    rows, roster = load_videos()
    kept, dup_rows = dedupe(rows, roster)
    save('video_dedupe', dup_rows)
    rows = sorted(kept, key=lambda r: (r['person_id'], r['bvid']))
    n_total, n_kept = len(rows) + len(dup_rows), len(rows)
    people = sorted({r['person_id'] for r in rows})
    print(f'videos total={n_total} kept={n_kept} cross-group dups={len(dup_rows)} persons={len(people)}')

    y = np.log1p(np.array([int(r['views']) for r in rows], dtype=float))
    groups = np.array([r['person_id'] for r in rows])
    X_struct, names = features(rows, roster)
    titles = [r['title'] for r in rows]
    captured = date.fromisoformat(max(r['captured_date'] for r in rows))
    age_days = np.array([(captured - date.fromisoformat(r['publish_date'])).days for r in rows], dtype=float)
    X_age = np.column_stack([X_struct, np.log1p(age_days), age_days / 365.25])

    folds = list(GroupKFold(n_splits=N_SPLITS).split(X_struct, y, groups))

    SPECS = [('post_only', X_struct), ('with_video_age', X_age)]
    pred_all = {}
    fold_rows, summary = [], []
    rf_importance, ridge_coef, terms_note = [], [], None
    for spec, X in SPECS:
        log_pred = {m: np.zeros(len(rows)) for m in ('ridge', 'random_forest', 'train_median')}
        for k, (tr, te) in enumerate(folds, 1):
            assert not set(groups[tr]) & set(groups[te])
            vec = TfidfVectorizer(analyzer='char_wb', ngram_range=(1, 2), min_df=5, max_features=4000,
                                  sublinear_tf=True)
            T_tr = vec.fit_transform([titles[i] for i in tr])
            T_te = vec.transform([titles[i] for i in te])
            sc = StandardScaler().fit(X[tr])
            A_tr = sparse.hstack([sparse.csr_matrix(sc.transform(X[tr])), T_tr]).tocsr()
            A_te = sparse.hstack([sparse.csr_matrix(sc.transform(X[te])), T_te]).tocsr()
            ridge = Ridge(alpha=3.0).fit(A_tr, y[tr])
            rf = RandomForestRegressor(n_estimators=300, random_state=SEED, n_jobs=1,
                                       min_samples_leaf=5).fit(X[tr], y[tr])
            log_pred['ridge'][te] = ridge.predict(A_te)
            log_pred['random_forest'][te] = rf.predict(X[te])
            log_pred['train_median'][te] = float(np.median(y[tr]))
            for m in log_pred:
                pv = np.maximum(0, np.expm1(log_pred[m][te]))
                fold_rows.append(dict(spec=spec, fold=k, model=m, n_train=len(tr), n_test=len(te),
                                      persons_test='|'.join(sorted(set(groups[te]))),
                                      MAE=round(float(np.mean(np.abs(pv - np.expm1(y[te])))), 1),
                                      MAE_log=round(float(np.mean(np.abs(log_pred[m][te] - y[te]))), 4)))
            if spec == 'post_only':
                rf_importance.append(rf.feature_importances_)
                ridge_coef.append(ridge.coef_[:len(names)])
                if k == 1:
                    vec_terms = np.array(vec.get_feature_names_out())
                    term_coef = ridge.coef_[len(names):]
        pred_all[spec] = log_pred
        for m in log_pred:
            pv = np.maximum(0, np.expm1(log_pred[m]))
            err = np.abs(pv - np.expm1(y))
            summary.append(dict(spec=spec, model=m, n=len(rows), unit='次（播放量）',
                                window='全期视频，按人物 5 折',
                                MAE=round(float(err.mean()), 1), MedAE=round(float(np.median(err)), 1),
                                MAE_log=round(float(np.mean(np.abs(log_pred[m] - y))), 4),
                                MedAE_log=round(float(np.median(np.abs(log_pred[m] - y))), 4),
                                max_error=round(float(err.max()), 1),
                                largest_error_bvid=rows[int(err.argmax())]['bvid']))
    save('R09_video', summary)
    save('R09_video_folds', fold_rows)
    assert terms_note is None
    pred, log_pred = None, pred_all['post_only']
    pred = {m: np.maximum(0, np.expm1(log_pred[m])) for m in log_pred}

    imp = np.mean(rf_importance, axis=0)
    order = np.argsort(imp)[::-1][:15]
    coef = np.mean(ridge_coef, axis=0)
    order_c = np.argsort(np.abs(coef))[::-1][:15]
    importance = ([dict(model='random_forest', feature=names[i], value=round(float(imp[i]), 4))
                   for i in order]
                  + [dict(model='ridge_std_coef', feature=names[i], value=round(float(coef[i]), 4))
                     for i in order_c])
    save('R09_video_importance', importance)

    # TF-IDF 词项：用第 1 折系数做一次直观排序（仅作解释，不参与结论）
    terms_sorted = np.argsort(np.abs(term_coef))[::-1][:TOP_TERMS]
    save('R09_video_terms', [dict(term=str(vec_terms[terms_sorted[i]]), coef=round(float(term_coef[terms_sorted[i]]), 4))
                             for i in range(TOP_TERMS)])

    pred_rows = []
    for i, r in enumerate(rows):
        pred_rows.append(dict(bvid=r['bvid'], person_id=r['person_id'], name_zh=r['name_zh'],
                              publish_date=r['publish_date'], views=int(r['views']),
                              danmaku=int(r['danmaku']), title=r['title'],
                              pred_ridge=round(float(pred['ridge'][i]), 1),
                              pred_random_forest=round(float(pred['random_forest'][i]), 1),
                              pred_train_median=round(float(pred['train_median'][i]), 1),
                              err_ridge=round(float(pred['ridge'][i] - np.expm1(y[i])), 1),
                              err_random_forest=round(float(pred['random_forest'][i] - np.expm1(y[i])), 1),
                              err_train_median=round(float(pred['train_median'][i] - np.expm1(y[i])), 1)))
    save('R09_video_predictions', pred_rows)

    worst = sorted(pred_rows, key=lambda r: -max(abs(r['err_ridge']), abs(r['err_random_forest'])))[:12]
    save('R09_video_residuals', worst)

    print('video model summary:')
    for s in summary:
        print('  ', s['model'], 'MAE', s['MAE'], 'MedAE', s['MedAE'], 'MAE_log', s['MAE_log'])
    return summary


if __name__ == '__main__':
    main()
