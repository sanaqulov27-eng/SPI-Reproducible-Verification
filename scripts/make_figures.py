import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, sys
import os
BASE=sys.argv[1]; OUT=sys.argv[2]  # BASE = package root
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False})
BLUE,ORANGE,AQUA,VIOLET='#257de0','#f47230','#00b894','#6a4ce2'; INK,INK2,GRID='#191919','#666666','#e6e6e6'
v3=pd.read_csv(BASE+'/raw_vintages/SPI_index_v3.0.csv'); v4=pd.read_csv(BASE+'/raw_vintages/SPI_index_v4.0.csv')
f=['SPI.INDEX','SPI.INDEX.PIL1','SPI.INDEX.PIL2','SPI.INDEX.PIL3','SPI.INDEX.PIL4','SPI.INDEX.PIL5']
nm=['Overall SPI','P1 Data use','P2 Data services','P3 Data products','P4 Data sources','P5 Data infrastructure']
u4=v4[v4.iso3c=='UZB'].set_index('date'); u3=v3[v3.iso3c=='UZB'].set_index('date'); yrs=list(range(2016,2025))
# Figure 1: small multiples, one panel per score; v4.0 line, v3.0 value marked only where v4.0 revised it
fig,axs=plt.subplots(2,3,figsize=(7.4,4.6),dpi=300,sharex=True,sharey=True)
for ax,c,n in zip(axs.flat,f,nm):
    ax.plot(yrs,u4.loc[yrs,c],'-o',color=BLUE,lw=1.8,ms=3.5,zorder=3,label='v4.0 (pinned release)')
    y3=[y for y in range(2016,2024) if abs(u3.loc[y,c]-u4.loc[y,c])>1e-6]
    ax.plot(y3,u3.loc[y3,c],'s',mfc='white',mec=ORANGE,mew=1.3,ms=5,ls='none',zorder=4,label='v3.0 value, where revised in v4.0')
    ax.set_title(n,loc='left',fontsize=8.5,color=INK); ax.set_ylim(0,105); ax.set_xticks([2016,2018,2020,2022,2024])
    ax.grid(color=GRID,lw=.6); ax.tick_params(labelsize=7.5,colors=INK2)
    above = c in ('SPI.INDEX.PIL1','SPI.INDEX.PIL4')
    ax.annotate(f"{u4.loc[2024,c]:.1f}",(2024,u4.loc[2024,c]),xytext=(-2,6 if above else -11),textcoords='offset points',ha='right',fontsize=7,color=INK2)
for ax in axs[:,0]: ax.set_ylabel('Score (0-100)',fontsize=8)
h,l=axs[0,0].get_legend_handles_labels(); fig.legend(h,l,loc='lower center',ncol=2,frameon=False,fontsize=7.5)
fig.tight_layout(rect=(0,0.06,1,1)); fig.savefig(OUT+'Figure1.png'); fig.savefig(OUT+'Figure1.pdf'); plt.close(fig)
# Figure 2
E=pd.read_csv(BASE+'/results/e2e_field_summary.csv')
st=['1 indicator (after geospatial rule + LOCF)','2 dimension','3 pillar','4 overall']
lab={st[0]:'Indicators\n(52 fields)',st[1]:'Dimensions\n(15 fields)',st[2]:'Pillars\n(5 fields)',st[3]:'Overall\n(1 field)'}
fig,(a,b)=plt.subplots(1,2,figsize=(8.0,3.9),dpi=300,gridspec_kw={'width_ratios':[1.4,1]})
floor=1e-17; rng=np.random.default_rng(1)
for i,s in enumerate(st):
    d=E[E.stage==s]; y=d.max_abs_diff.replace(0,floor).values; x=i+rng.uniform(-.2,.2,len(y))
    ex=d.max_abs_diff.values==0
    a.scatter(x[~ex],y[~ex],s=14,color='#0b5a8a',alpha=.85,zorder=3)
    a.scatter(x[ex],y[ex],s=14,facecolor='white',edgecolor='#0b5a8a',alpha=.9,zorder=3)
a.set_yscale('log'); a.set_ylim(5e-18,1e-6); a.axhline(1e-9,color='#b83a3a',ls='--',lw=1); a.text(3.45,1.6e-9,'tolerance 1e-9',color='#b83a3a',ha='right',fontsize=7.5)
a.set_xticks(range(4)); a.set_xticklabels([lab[s] for s in st],fontsize=7.5); a.set_ylabel('Maximum absolute difference per field')
a.text(3.45,7e-18,'open circles: difference exactly 0',fontsize=7,ha='right')
a.set_title('a  Largest difference per field',loc='left',fontsize=9); a.grid(alpha=.25,axis='y')
g=E.groupby('stage').agg(n=('n_nonmissing','sum'),mm=('n_mismatch','sum')).loc[st]
b.bar(range(4),g.n,color='#3a9a55'); 
for i,(n,m) in enumerate(zip(g.n,g.mm)): b.text(i,n*1.15,f'{n:,}\n{m} mism.',ha='center',va='bottom',fontsize=7)
b.set_yscale('log'); b.set_ylim(1000,1.2e6); b.set_xticks(range(4)); b.set_xticklabels(['Indic.','Dim.','Pillars','Overall'],fontsize=7.5)
b.set_ylabel('Non-missing cells compared'); b.set_title('b  Cells compared per stage',loc='left',fontsize=9)
fig.tight_layout(); fig.savefig(OUT+'Figure2.png'); fig.savefig(OUT+'Figure2.pdf'); plt.close(fig)
# Figure 3: (a) share revised incl. cumulative v1.0->v4.0, (b) overall-score revisions v3.0->v4.0, (c) pillar-level revisions v3.0->v4.0
R=pd.read_csv(BASE+'/results/vintage_revisions_summary.csv')
fig=plt.figure(figsize=(7.4,5.6),dpi=300); gs=fig.add_gridspec(2,2,height_ratios=[1,1.05])
a=fig.add_subplot(gs[0,:]); b=fig.add_subplot(gs[1,0]); cc=fig.add_subplot(gs[1,1])
pairs=[('v1.0','v2.0'),('v2.0','v3.0'),('v3.0','v4.0'),('v1.0','v4.0')]; cols=[BLUE,ORANGE,AQUA,VIOLET]; w=.2
for j,((o_,n_),cl) in enumerate(zip(pairs,cols)):
    d=R[(R.older==o_)&(R.newer==n_)].set_index('field').loc[f]
    a.bar(np.arange(6)+(j-1.5)*w,d.share_revised*100,w*0.9,label=f'{o_} to {n_}'+(' (cumulative)' if (o_,n_)==('v1.0','v4.0') else ''),color=cl,zorder=3)
a.set_xticks(range(6)); a.set_xticklabels(['Overall','P1','P2','P3','P4','P5'],fontsize=8); a.set_ylabel('Country-years revised (%)',fontsize=8)
a.set_ylim(0,100); a.legend(fontsize=7.2,ncol=4,frameon=False,loc='upper center',bbox_to_anchor=(.5,1.17)); a.grid(color=GRID,lw=.6,axis='y')
a.set_title('a  Share of published values revised',loc='left',fontsize=9,pad=20); a.tick_params(labelsize=7.5,colors=INK2)
x3=v3.set_index(['iso3c','date']); x4=v4.set_index(['iso3c','date'])
idx=x3['SPI.INDEX'].dropna().index.intersection(x4['SPI.INDEX'].dropna().index); dd=(x4.loc[idx,'SPI.INDEX']-x3.loc[idx,'SPI.INDEX'])
b.hist(dd[dd.abs()>1e-6],bins=np.arange(-8.5,8.6,.5),color=BLUE,edgecolor='white',lw=.5,zorder=3); b.set_yscale('log')
b.set_xlabel('Revision, v4.0 minus v3.0 (points)',fontsize=8); b.set_ylabel('Country-years (log scale)',fontsize=8); b.grid(color=GRID,lw=.6,axis='y')
b.set_title(f'b  Overall score ({int((dd.abs()>1e-6).sum())} revised of {len(idx):,})',loc='left',fontsize=9); b.tick_params(labelsize=7.5,colors=INK2)
rng=np.random.default_rng(3); ylab=[]
for k,(p,lab) in enumerate([('SPI.INDEX.PIL1','P1'),('SPI.INDEX.PIL4','P4'),('SPI.INDEX.PIL5','P5')]):
    ii=x3[p].dropna().index.intersection(x4[p].dropna().index); r=(x4.loc[ii,p]-x3.loc[ii,p]); r=r[r.abs()>1e-6]
    cc.scatter(r,k+rng.uniform(-.28,.28,len(r)),s=6,color=BLUE,alpha=.45,lw=0,zorder=3); ylab.append(f'{lab} (n={len(r)})')
cc.set_yticks(range(3)); cc.set_yticklabels(ylab,fontsize=7.5); cc.set_xlabel('Revision, v4.0 minus v3.0 (points)',fontsize=8)
cc.axvline(0,color=INK2,lw=.6); cc.grid(color=GRID,lw=.6,axis='x'); cc.set_title('c  Pillar scores (revised values)',loc='left',fontsize=9); cc.tick_params(labelsize=7.5,colors=INK2)
cc.invert_yaxis()
fig.tight_layout(); fig.savefig(OUT+'Figure3.png'); fig.savefig(OUT+'Figure3.pdf'); plt.close(fig)
print('ok')
