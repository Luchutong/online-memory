"""Render six report panels from their CSV tables."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from model import HERE, TAB, read, np
from describe import PLAT

OUT = HERE/'figures'
OUT.mkdir(exist_ok=True)
names = {f.name for f in font_manager.fontManager.ttflist}
font = next((s for s in ['Microsoft YaHei','Noto Sans CJK SC','Noto Sans SC','PingFang SC','SimHei'] if s in names),None)
if not font:
    raise RuntimeError('请安装 Noto Sans CJK SC 或微软雅黑')
ink,blue,green,orange,muted = '#17354D','#3869A6','#087E78','#CC622F','#536D80'
mpl.rcParams.update({'font.family':font,'font.size':11,'text.color':ink,'axes.labelcolor':muted,
                     'xtick.color':muted,'ytick.color':ink,'axes.unicode_minus':False,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
                     'axes.spines.bottom':False,'xtick.major.size':0,'ytick.major.size':0})


def table(name):
    return list(read(TAB/(name+'.csv')))


def canvas(tag,title,subtitle,height=6.4):
    fig = plt.figure(figsize=(11,height))
    fig.text(.045,.93,tag,color=green,weight='bold',size=15)
    fig.text(.125,.93,title,weight='bold',size=17)
    fig.text(.045,.865,subtitle,size=11,color=muted)
    return fig


def finish(fig,tag,note):
    fig.text(.045,.04,note,color=muted,size=10)
    fig.savefig(OUT/(tag+'.png'),dpi=200,facecolor='white')
    plt.close(fig)


def bar(ax,y,values,color,limit):
    ax.barh(y,values,color=color,height=.58)
    ax.set_xlim(0,limit)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color='#DFE8EC')
    ax.invert_yaxis()
    for i,v in enumerate(values):
        ax.text(v+limit*.012,i,f'{v:,}',va='center',fontsize=10)


def render():
    raw = {r['source']:r for r in table('S01')}
    fig = canvas('S01','各来源的入库与审核情况','按记录行计数，同一条自动候选与人工复核结果只计一次。右侧色条表示纳入比例。',7)
    ax = fig.add_axes([.045,.13,.92,.68])
    ax.set(xlim=(0,100),ylim=(10.6,-1.1))
    ax.axis('off')
    for x,label in zip([0,32,45,55,65,82],['来源','总行数','已纳入','待核','排除','纳入率']):
        ax.text(x,-.65,label,ha='left' if not x else 'right',weight='bold')
    keys = 'views views_desktop views_mobile-web views_mobile-app weibo_archive zhihu_archive events bilibili_social weibo_social douyin_social'.split()
    for i,(key,label) in enumerate(zip(keys,['百科全端','百科桌面端','百科移动网页','百科移动应用','微博榜单','知乎榜单','事件记录','B 站内容','微博内容与话题','抖音内容与话题'])):
        r = raw[key]
        if i%2==0:
            ax.axhspan(i-.48,i+.48,color='#F0F5F8')
        ax.text(0,i,label,va='center')
        for x,f in zip([32,45,55,65],['total','accepted','review','excluded']):
            ax.text(x,i,format(int(r[f]),','),ha='right',va='center')
        rate = int(r['accepted'])/int(r['total'])
        ax.text(82,i,f'{rate:.1%}',ha='right',va='center')
        ax.barh(i,15,left=84,color='#DAE4EB',height=.33)
        ax.barh(i,15*rate,left=84,color=green,height=.33)
    finish(fig,'S01','百科分端与全端有重叠，不累加。三平台纳入 1,932 行，其中话题入口 589 行，单条内容 1,343 行。')

    fig = canvas('S04','作品发布日距人物逝世日有多久？','1,343 条单条内容中，1,057 条发布于逝世日之后。日期待核的作品单列。')
    ax = fig.add_axes([.18,.15,.76,.66])
    labels = list(dict.fromkeys(r['relative_days'] for r in table('S04')))
    vals = [sum(int(r['n']) for r in table('S04') if r['relative_days']==l and r['scope']=='all') for l in labels]
    bar(ax,range(len(vals)),vals,[blue,blue]+[green]*6+['#98AAB7'],max(vals)*1.12)
    ax.set_yticks(range(len(vals)),[l+' 天' if l[0].isdigit() else l for l in labels])
    finish(fig,'S04','横轴为发布条数。各时间段长度不同，不能从柱长推断每日发布频率。上传时间可能晚于录制时间。')

    fig = canvas('S05','互动字段有多大比例未填？','仅比较三平台均有作品的 8 人，共 540 条。每格分母为该平台的单条内容数。',5.4)
    ax = fig.add_axes([.18,.22,.78,.49])
    a = [r for r in table('S05') if r['scope']=='common8']
    mat = np.array([float(r['percent']) for r in a]).reshape(3,5)
    ax.imshow(mat,cmap=LinearSegmentedColormap.from_list('lack',['#EDF6F5','#79BBB4','#105566']),vmin=0,vmax=100,aspect='auto')
    ax.set_xticks(range(5),['播放','点赞','评论','分享 / 转发','弹幕或收藏'])
    ax.set_yticks(range(3),[f"{name}（{a[i*5]['denominator']} 条）" for i,name in enumerate(PLAT.values())])
    ax.xaxis.tick_top()
    for (i,j),v in np.ndenumerate(mat):
        ax.text(j,i,f'{v:.1f}%',ha='center',va='center',color='white' if v>65 else ink,size=14)
    finish(fig,'S05','空值包括未展示、仅显示约数及字段不适用。100% 未填不代表没有互动。全样本缺测率另列于底表。')

    fig = canvas('S07','各人物的逝后发布样本量','按可核日期统计 29 人。绿色为三平台共同覆盖的 8 人，蓝色为仅有 B 站作品的人物。',8.2)
    data = sorted([r for r in table('S07') if r['post_n']],key=lambda r:-int(r['post_n']))
    for j,group in enumerate([data[:15],data[15:]]):
        ax = fig.add_axes([.176+j*.49,.13,.293,.68])
        bar(ax,range(len(group)),[int(r['post_n']) for r in group],[green if r['common8']=='1' else blue for r in group],88)
        ax.set_yticks(range(len(group)),[r['name'] for r in group],fontsize=10)
        ax.set_ylim(14.6,-.6)
    finish(fig,'S07','横轴为条数。样本数量受平台覆盖与抽样配额影响，不代表热度排名。墨茶的 33 条记录因日期待核未绘入。')

    fig = canvas('R06','张雪峰的上榜频率与百科查阅量','2025 年与 2026 年同期比较。两个年度的 6 月均有完整的 30 天记录。')
    data = table('R06')
    for j,(key,title,lim) in enumerate([('per_10000','微博榜单命中数（条 / 万条）',11),('wiki_median_views_per_day','百科日浏览量中位数（次 / 日）',715)]):
        ax = fig.add_axes([.095+.485*j,.24,.365,.49])
        ax.set_title(title,loc='left',size=12,pad=16)
        for year,c,offset in [(2025,blue,-.18),(2026,green,.18)]:
            vals = [float(r[key]) for r in data if r['month'].startswith(str(year))]
            bars = ax.bar(np.arange(3)+offset,vals,.33,color=c,label=str(year))
            ax.bar_label(bars,labels=[f'{v:.2f}' if j==0 else f'{v:g}' for v in vals],padding=3,fontsize=10)
        ax.set_xticks(range(3),['5 月','6 月','7 月'])
        ax.set_ylim(0,lim)
        ax.set_axisbelow(True)
        ax.grid(axis='y',color='#E0E8ED')
    ax.legend(frameon=False,ncol=2,bbox_to_anchor=(1.06,1.42),loc='upper right')
    fig.text(.045,.115,'两年高考均于 6 月 7 日开考。2026 年 6 月 6 日团队代发祝福，次日上榜。',size=10)
    finish(fig,'R06','6 月归档命中数分别为 12 / 13,235 和 1 / 7,312。两年 6 月查阅量都低于当年 5 月，不能归因于高考。')

    fig = canvas('R09','两种回归在留出人物上的平均误差接近','训练 31 人，固定留出 10 人。目标为逝世后第 31–90 天日均浏览量，误差越小越好。',5.3)
    ax = fig.add_axes([.21,.235,.735,.515])
    vals = [float(r['MAE']) for r in table('R09') if r['split']=='holdout']
    bar(ax,range(3),vals,[blue,green,'#91A5B4'],max(vals)*1.2)
    for t,v in zip(ax.texts,vals):
        t.set_text(f'{v:.2f}')
    ax.set_yticks(range(3),['岭回归','随机森林','训练集中位数'])
    ax.set_xlabel('平均绝对误差（次 / 日）')
    finish(fig,'R09','去掉金庸后，岭回归误差低于随机森林。逐人误差与敏感性结果见配套表。')
