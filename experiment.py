"""Experiment readout (intention-to-treat, per assigned user). Run after run.py."""
import duckdb, numpy as np, pandas as pd
from scipy import stats
con = duckdb.connect()
o = con.execute("SELECT * FROM 'data/orders_clean.parquet'").df()
e = pd.read_csv('data/raw/experiment_assignment.csv'); c = pd.read_csv('data/raw/customers.csv')
u = e.merge(c, on='customer_id').set_index('customer_id')
post, pre = o[o.since_launch], o[~o.since_launch]
night = post[post.is_night]
def add(name, s): u[name] = s.reindex(u.index).fillna(0)
add('pre_orders', pre.groupby('customer_id').size()); add('pre_gmv', pre.groupby('customer_id').gmv.sum())
add('n_orders', night.groupby('customer_id').size()); add('n_gmv', night.groupby('customer_id').gmv.sum())
add('n_margin', night.groupby('customer_id').margin.sum())
add('n_var', (night.margin + night.store_cost).groupby(night.customer_id).sum())
add('day_orders', post[~post.is_night].groupby('customer_id').size())
add('all_orders', post.groupby('customer_id').size()); add('all_margin', post.groupby('customer_id').margin.sum())
add('all_var', (post.margin + post.store_cost).groupby(post.customer_id).sum())
u['converted'] = (u.n_orders > 0).astype(float)
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']

print('--- randomisation')
print('sizes', len(T), len(C), 'SRM p =', stats.chisquare([len(T), len(C)]).pvalue)
for m in ['pre_orders','pre_gmv']:
    sd = np.sqrt((T[m].var()+C[m].var())/2)
    print(m, round(T[m].mean(),3), round(C[m].mean(),3), 'SMD', round((T[m].mean()-C[m].mean())/sd,4), 'p', round(stats.ttest_ind(T[m],C[m],equal_var=False).pvalue,3))
u['signup_month'] = u.signup_date.str[:7]
for m in ['city','signup_month']:
    print(m, 'chi-square p =', round(stats.chi2_contingency(pd.crosstab(u[m], u.experiment_group))[1],3))

def mean_row(name, m):
    a, b = T[m], C[m]; d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    return [name, a.mean(), b.mean(), d, d-1.96*se, d+1.96*se, 2*stats.norm.sf(abs(d/se))]
def ratio_row(name, num, den):  # delta method, clustered by user
    def f(g):
        x, y = g[num], g[den]; r = x.sum()/y.sum(); return r, (x-r*y).var()/(len(g)*y.mean()**2)
    (a,va),(b,vb) = f(T), f(C); d=a-b; se=np.sqrt(va+vb)
    return [name, a, b, d, d-1.96*se, d+1.96*se, 2*stats.norm.sf(abs(d/se))]
res = pd.DataFrame([
    mean_row('Conversion: share with a night order','converted'),
    mean_row('Night orders per user','n_orders'),
    ratio_row('Night AOV (Rs)','n_gmv','n_orders'),
    ratio_row('Night margin per order (Rs, fully loaded)','n_margin','n_orders'),
    ratio_row('Night margin per order (Rs, before store cost)','n_var','n_orders'),
    mean_row('Night margin per user before store cost (Rs)','n_var'),
    mean_row('Day orders per user','day_orders'),
    mean_row('All orders per user','all_orders'),
    mean_row('Total margin per user before store cost (Rs)','all_var'),
], columns=['metric','free_delivery','control','diff','ci_low','ci_high','p_value'])
print('\n--- effects'); print(res.round(4).to_string(index=False))
res.to_csv('data/experiment_results.csv', index=False)

print('\n--- weekly lift in night orders per user (novelty check)')
rows=[]
for w,g in night.groupby('week'):
    k = g.groupby('customer_id').size().reindex(u.index).fillna(0)
    a,b = k[u.experiment_group=='free_delivery'], k[u.experiment_group=='control']
    se=np.sqrt(a.var()/len(a)+b.var()/len(b)); d=a.mean()-b.mean()
    rows.append([str(w)[:10], a.mean(), b.mean(), 100*d/b.mean(), 100*(d-1.96*se)/b.mean(), 100*(d+1.96*se)/b.mean()])
w = pd.DataFrame(rows, columns=['week','free','control','lift_pct','lo','hi']); print(w.round(3).to_string(index=False))
w.to_csv('data/experiment_weekly.csv', index=False)
s = stats.linregress(range(len(w)), w.lift_pct); print('slope pts/week', round(s.slope,2), 'p', round(s.pvalue,4))

print('\n--- bonus: do night users order more in the day? (day orders per user)')
u['night_user']=u.converted.map({1:'night user',0:'not'})
pre_day = pre.groupby('customer_id').size(); u['pre_day']=pre_day.reindex(u.index).fillna(0)
print(u.groupby('night_user')[['pre_day','day_orders']].mean().round(3))
