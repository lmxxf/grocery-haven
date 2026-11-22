import torch
from astc_core import plan
h=torch.ones(42,32);chi=torch.ones(42)*.2;psi=chi.clone();protected=torch.zeros(42,dtype=torch.bool);protected[:2]=True;protected[8:11]=True;clue=(12,21)
for name in ['Full-KV','ASTC-Native','ASTC-GDN-25%','L10-Forced-4to1-Merge','L10-Eviction-25%']:
 out,p,a=plan(h,chi,psi,protected,2,42,clue,name)
 assert torch.allclose(out,torch.ones_like(out));assert bool((p[1:]>p[:-1]).all())
 if name=='ASTC-Native':assert a['protected_members_merged_or_dropped']==0 and a['max_group_relative_error']<=.5
 if name=='ASTC-GDN-25%':assert a['retained_document_slots']==40//4
 if name.startswith('L10-'):assert a['clue_effective_slots']==9//4
 print(name,len(out),a['protected_members_merged_or_dropped'])
print('PASS native hard protection,postcast bound,strict budget,forced clue budget,ordered original positions')
