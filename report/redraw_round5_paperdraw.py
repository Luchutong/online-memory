from pathlib import Path
import csv
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'figures_paperdraw'
OUT.mkdir(exist_ok=True)
# PaperDraw-inspired palette
PETROL = '#144956'
PETROL_MID = '#216A7B'
RUST = '#8E3122'
OCHRE = '#845A16'
SLATE = '#4C5A68'
PALE = '#EEF5F7'
RUST_PALE = '#FAF1EE'
GRID = '#D6DEE6'
FONT = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc'
FONT_B = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc'
if Path(FONT).exists():
    font_manager.fontManager.addfont(FONT)
    font_manager.fontManager.addfont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    matplotlib.rcParams['font.family'] = 'Noto Serif CJK JP'
    matplotlib.rcParams['font.sans-serif'] = ['Noto Sans CJK JP', 'DejaVu Sans']
matplotlib.rcParams.update({
    'axes.edgecolor': GRID, 'axes.linewidth': 0.7, 'axes.labelcolor': SLATE,
    'xtick.color': SLATE, 'ytick.color': SLATE, 'axes.titlesize': 13,
    'axes.titleweight': 'bold', 'figure.dpi': 180, 'savefig.dpi': 300,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})

def finish(ax, title, subtitle=None):
    ax.set_title(title, loc='left', color=PETROL, pad=6)
    if subtitle:
        ax.text(0, 1.115, subtitle, transform=ax.transAxes, color=SLATE, fontsize=8.5, va='bottom')
    ax.grid(axis='y', color=GRID, linewidth=.55, alpha=.75)
    ax.set_axisbelow(True)
    for s in ['top','right']:
        ax.spines[s].set_visible(False)
    ax.spines['left'].set_color(GRID); ax.spines['bottom'].set_color(GRID)
    ax.tick_params(length=0)

def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT/name, bbox_inches='tight')
    fig.savefig(OUT/name.replace('.pdf', '.png'), bbox_inches='tight', dpi=180)
    plt.close(fig)

# 1 Kobe timeline
years=['2020','2021','2022','2023','2024','2025','2026*']
n=[330,99,112,65,89,81,13]
fare=[65,23,9,1,2,6,1]
old=[14,3,6,0,5,2,0]
new=[0,0,0,8,5,6,1]
fig, ax = plt.subplots(figsize=(8.5,4.4))
x=range(len(years)); w=.22
ax.bar([i-w for i in x], n, width=w, color=PETROL, label='全部发送')
ax.bar(x, fare, width=w, color=OCHRE, label='送别词')
ax.bar([i+w for i in x], old, width=w, color=PETROL_MID, label='“老大”')
ax.bar([i+2*w for i in x], new, width=w, color=RUST, label='“牢大”')
ax.set_xticks(list(x)); ax.set_xticklabels(years)
ax.set_ylabel('发送次数')
finish(ax, '科比样本中的称谓变化', '历史快照可见记录，2026* 为残段；发送次数不是用户数')
ax.legend(frameon=False, ncol=4, loc='upper right', fontsize=8)
save(fig,'fig_kobe_timeline.pdf')

# 2 Zhang monthly
months=[]; N=[]; F=[]; R=[]; E=[]
with open(ROOT.parent/'analysis/round4/zhang.csv',encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        months.append(row['month'][5:]); N.append(int(row['n'])); F.append(int(row['farewell'])); R.append(int(row['run_quote'])); E.append(int(row['eight_blocks']))
fig, ax1 = plt.subplots(figsize=(8.5,4.4)); x=range(len(months))
ax1.bar(x,N,color=PALE,edgecolor=PETROL_MID,linewidth=.8,label='全部发送')
ax1.set_ylabel('发送次数',color=SLATE); ax1.set_xticks(list(x)); ax1.set_xticklabels(months)
ax2=ax1.twinx(); ax2.plot(x,[100*f/n for f,n in zip(F,N)],color=RUST,marker='o',lw=2,label='送别词占比')
ax2.plot(x,[100*(r+e)/n for r,e,n in zip(R,E,N)],color=OCHRE,marker='s',lw=1.8,label='跑步/八格词项占比')
ax2.set_ylabel('占该月发送的百分比'); ax2.set_ylim(0,max([100*f/n for f,n in zip(F,N)]+[100*(r+e)/n for r,e,n in zip(R,E,N)])*1.35)
finish(ax1,'张雪峰样本的月度分化','词项占比按发送次数计算，未将其解释为态度或动机')
lines,labels=[],[]
for a in [ax1,ax2]:
    l,lab=a.get_legend_handles_labels(); lines+=l; labels+=lab
ax1.legend(lines,labels,frameon=False,ncol=3,loc='upper right',fontsize=8)
save(fig,'fig_zhang_month.pdf')

# 3 Zhang works candidate
labels=['高校旧课','群嘲讨论','地狱梗讨论','张雪峰千古']
ns=[1105,1200,1200,1200]; q=[3,365,82,113]
fig, ax=plt.subplots(figsize=(8.5,4.2)); x=range(4); w=.35
ax.bar([i-w/2 for i in x],ns,width=w,color=PETROL,label='身后发送')
ax.bar([i+w/2 for i in x],q,width=w,color=RUST,label='Qwen 候选')
ax.set_xticks(list(x)); ax.set_xticklabels(labels); ax.set_ylabel('次数')
finish(ax,'张雪峰：同一逝者的四间“教室”','Qwen 数字是筛选候选，不是已确认的玩梗比例')
ax.legend(frameon=False,loc='upper right',fontsize=8)
for i,v in enumerate(q): ax.text(i+w/2,v+max(q)*.015,str(v),ha='center',fontsize=8,color=RUST)
save(fig,'fig_zhang_works.pdf')

# 4 template propagation
labels=['你跑不过我','地狱一格/主世界八格','这门课不考']
counts=[64,12,3]; forms=[18,12,3]; works=[8,3,2]
fig, ax=plt.subplots(figsize=(8.5,4.2)); x=range(3); w=.24
ax.bar([i-w for i in x],counts,width=w,color=PETROL,label='发送次数')
ax.bar(x,forms,width=w,color=OCHRE,label='不同处理后文本')
ax.bar([i+w for i in x],works,width=w,color=RUST,label='涉及作品数')
ax.set_xticks(list(x)); ax.set_xticklabels(labels); ax.set_ylabel('数量')
finish(ax,'地狱梗的两种传播形态','重复发送保留，用于观察刷屏强度；文本数用于观察改写')
ax.legend(frameon=False,ncol=3,loc='upper right',fontsize=8)
save(fig,'fig_template_network.pdf')

# 5 model F1 death joke
labels=['RoBERTa\n单句','RoBERTa\n语境','Qwen\n盲测全集','Qwen\n剔除存疑']
vals=[.62745,.28571,.275,.30556]
fig,ax=plt.subplots(figsize=(8.5,4.2)); x=range(4)
bars=ax.bar(x,vals,color=[PETROL,PETROL_MID,RUST,OCHRE],width=.56)
ax.set_xticks(list(x)); ax.set_xticklabels(labels); ax.set_ylim(0,.75); ax.set_ylabel('F1')
finish(ax,'模型能找到什么，不能决定什么','不同评估集与口径，数值不可直接横向当作同一任务的总体准确率')
for b,v in zip(bars,vals): ax.text(b.get_x()+b.get_width()/2,v+.025,f'{v:.3f}',ha='center',color=PETROL,fontsize=9)
save(fig,'fig_model_f1.pdf')

# 6 challenge confusion
labels=['RoBERTa\n语境','Qwen3-8B']
tp=[1,11]; fp=[1,48]; fn=[20,10]; tn=[218,171]
fig,ax=plt.subplots(figsize=(8.5,4.4)); x=range(2); w=.18
for j,(vals,lab,c) in enumerate(zip([tp,fp,fn,tn],['TP','FP','FN','TN'],[PETROL,RUST,OCHRE,SLATE])):
    ax.bar([i+(j-1.5)*w for i in x],vals,width=w,label=lab,color=c)
ax.set_xticks(list(x)); ax.set_xticklabels(labels); ax.set_ylabel('样本数')
finish(ax,'盲测挑战集：四格结果','240 条冻结样本；明确死亡笑话 21 条，存疑样本仍保留在全集评估')
ax.legend(frameon=False,ncol=4,loc='upper right',fontsize=8)
save(fig,'fig_model_confusion.pdf')

# 7 order sensitivity
labels=['五分类\n相同','五分类\n改变','二元判断\n相同','二元判断\n改变']; vals=[222,78,260,40]
fig,ax=plt.subplots(figsize=(8.5,4.2)); colors=[PETROL,RUST,PETROL_MID,OCHRE]
b=ax.bar(range(4),vals,color=colors,width=.58); ax.set_xticks(range(4)); ax.set_xticklabels(labels); ax.set_ylabel('300 条测试中的数量'); ax.set_ylim(0,300)
finish(ax,'提示词选项顺序改变，判断会漂移','仅倒排 A–E 五个选项，未改变待判文本')
for bar,v in zip(b,vals): ax.text(bar.get_x()+bar.get_width()/2,v+7,str(v),ha='center',fontsize=10,color=PETROL)
save(fig,'fig_order_sensitivity.pdf')

# 8 topics dynamic top groups from m3_dynamic
rows=[]
with open(ROOT.parent/'analysis/round5/m3_dynamic.csv',encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        if r['history_only']=='0' and r['person'] in ('kobe','zhang_xuefeng') and int(r['topic']) in (3,4,5,7,11,12,17):
            rows.append(r)
fig,axs=plt.subplots(1,2,figsize=(9.4,4.8),sharey=False)
legend_handles=[]; legend_labels=[]
for ax,person,title in zip(axs,['kobe','zhang_xuefeng'],['科比：送别/称谓/笑点主题','张雪峰：送别/争议/笑点主题']):
    raw_ps=sorted(set(r['period'] for r in rows if r['person']==person), key=lambda z:int(z))
    if person=='zhang_xuefeng':
        labels_ps=[p[-2:] for p in raw_ps]
    else:
        labels_ps=raw_ps
    topics=[3,4,5,7,11,12,17]
    totals={t:sum(int(r['events']) for r in rows if r['person']==person and int(r['topic'])==t) for t in topics}
    top=sorted(topics,key=lambda t:totals[t],reverse=True)[:3]
    bottom=[0]*len(raw_ps); colors=[PETROL,RUST,OCHRE]
    for t,c in zip(top,colors):
        vals=[next((int(r['events']) for r in rows if r['person']==person and r['period']==p and int(r['topic'])==t),0) for p in raw_ps]
        bars=ax.bar(range(len(raw_ps)),vals,bottom=bottom,label=f'主题 {t}',color=c)
        if person=='kobe' or not legend_handles:
            legend_handles.append(bars[0]); legend_labels.append(f'主题 {t}')
        bottom=[a+b for a,b in zip(bottom,vals)]
    ax.set_title(title,loc='left',color=PETROL,fontsize=11,pad=16)
    ax.set_xlabel('发送年' if person=='kobe' else '发送月')
    ax.set_ylabel('事件数'); ax.set_xticks(range(len(raw_ps))); ax.set_xticklabels(labels_ps)
    ax.grid(axis='y',color=GRID,linewidth=.5); ax.set_axisbelow(True)
    for s in ['top','right']: ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
fig.suptitle('BGE-M3 主题动态：把“主题”当作结构线索而非心理标签',x=.03,ha='left',color=PETROL,fontsize=13,fontweight='bold',y=.985)
fig.text(.03,.935,'仅绘制本轮聚类中与送别、称谓、笑点和争议词项相关的前三个主题；主题编号在不同运行中不具固定语义。',color=SLATE,fontsize=8.5)
fig.legend(legend_handles,legend_labels,loc='lower center',ncol=3,frameon=False,fontsize=8,bbox_to_anchor=(.5,.005))
fig.tight_layout(rect=[0,.10,1,.89])
fig.savefig(OUT/'fig_topic_dynamic.pdf',bbox_inches='tight')
fig.savefig(OUT/'fig_topic_dynamic.png',bbox_inches='tight',dpi=180)
plt.close(fig)

print('generated', len(list(OUT.glob('*.pdf'))), 'figures in', OUT)
