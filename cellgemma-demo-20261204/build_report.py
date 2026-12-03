from artifact_io import ARTIFACT_ROOT, externalize_links, model_path
import json,csv
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,row))+' |' for row in rows])
def f(x):return '—' if x is None else f'{x:.4f}'
def main():
 analysis=read(ROOT/'analysis.json');env=read(ROOT/'environment.json'); manifest=read(ROOT/'manifest.json');prefix=read(ROOT/'prefix_audit.json')
 results=[read(p) for p in sorted((ARTIFACT_ROOT/'outputs').glob('C*.json'))]
 by={r['condition']['label']:r for r in results}; metrics={m['label']:m for m in analysis['metrics'].values()}
 annotations=read(ROOT/'gene_annotations.json') if (ROOT/'gene_annotations.json').exists() else {}
 def pair(a,b):
  if a==b:return dict(residual_cosine=1.,signed_top50_jaccard=1.,residual_rmse=0.,lfc_cosine=1.)
  return next(p for p in analysis['pairs'] if {p['label_a'],p['label_b']}=={a,b})
 def pp(a,b):
  return next(p for p in prefix['pairs'] if {p['a'],p['b']}=={a,b})
 def role(g):return annotations.get(g,{}).get('role','功能见原始注释；不强行归类')
 report=['# CellGemma 真机解剖与消融实测','',
 '2026-12-04 · DGX Spark / NVIDIA GB10 · 全 BF16 · 固定官方控制样本','',
 '## 归档路径','', '轻量代码与摘要在本目录；原始输出、输入向量、CSV 和日志在外置数据目录。原始文件链接为本机路径；GitHub 阅读者请用 [large_artifacts.json](large_artifacts.json) 查询文件大小、SHA-256 和恢复路径。设置 CELLGEMMA_ARTIFACT_ROOT 后重新运行 build_report.py 可刷新链接。','', '## 先看这次到底测了什么','',
 f'实际运行 **{len(results)} 次生成**（正常 EOS {sum(r["terminated_eos"] for r in results)} 次，达到长度上限 {sum(r["truncated"] for r in results)} 次），另有两次固定生成结果的数值解码消融。原始输出、完整 Prompt、全部基因的连续数值都保留，未挑选好看的样本。具体结论见下方各实验表及文末判定。','',
 '**本实验没有处理后真实表达标签。** 因而能回答“模型依赖什么输入、是否只输出均值、结果有多稳定”，不能凭这些实验宣称“对真实药效预测准确”或“已排除训练集记忆”。','',
 '## 1. 这台机器的输入与输出','',
 '输入是一份细胞的基因表达数组，加上处理条件。药物任务给名称、SMILES 分子结构字符串、浓度；K562 示例给 MYC 基因敲低及其功能关系图文字。输出不是聊天答案，也不是细胞图片，而是“哪些基因的表达相对平均处理反应还应再增加或减少”的有序列表。','',
 '计算顺序如下，数值均沿用官方代码：','',
 '```python\n# control 是归一化、log1p 后的表达向量，不是原始测序 count\nbaseline = maximum(0, control + dataset_mean_delta)\nprompt = condition + top1000(control) + top1000(baseline)\nsigned_ranked_genes = CellGemma(prompt)\nresidual = dataset_MLP(sign, rank, n_up, n_down, task_type, baseline_value)\npredicted = baseline + residual\nlfc = predicted - control\n```','',
 'Stage 1 只看到排序后的基因名，数值大小没有直接喂进去。Stage 2 是共享于各基因的小 MLP：它不读药名、SMILES，也不读基因名本身；它根据方向、各自列表内的排名、上下调列表长度和该基因的基线值，输出连续残差。未被点名的基因残差为零，最终保留均值预测。','',
 '**`+GENE` 是比均值预测更高，不保证比未处理控制更高。** 最终相对控制的变化要看 LFC 列。这里的 LFC 是官方命名，实际计算为 log1p 表达空间中的差，不是额外算的 log2 fold change。MLP 也不是逐字打印正负号的程序，最终数值以实际解码为准。','',
 '分词器实查：`MYC → [277135]`，`+MYC → [236862, 277135]`，`-MYC → [236772, 277135]`。一个基因名可以是一个专用词元，正负号另占一个词元。完整检查见 `tokenization_examples.json`。','',
 '### 两个代表性样本','', '以下固定选预先编号的 Panobinostat draw1 与 K562 draw4，temperature=0.7；不按输出好坏挑样本。完整性以 EOS 状态为准。','']
 for label,ds,title in [('sample_Pano_draw1','tahoe','Tahoe：Panobinostat 0.5 uM（官方温度）'),('sample_k562_draw4','k562','K562：MYC 敲低（官方温度）')]:
  r=by[label];inp=read(ARTIFACT_ROOT/f'input_{ds}.json');idx={g:i for i,g in enumerate(r['genes'])}
  report += [f'#### {title}', '',f"官方样本 `{inp['cell_id']}`，`cells[0]`，**{len(r['genes']):,} 维**。生成 {r['output_tokens']} 个 token，正常 EOS：{r['terminated_eos']}。",'']
  source=r['condition']['prompt'].split('Source: ')[1].split('\n\n')[0].split()
  report += ['输入向量里最前面的高表达基因：','',table(['基因','输入值','系统角色'],[[g,f(inp['control_expression'][idx[g]]),role(g)] for g in source[:8]]),'',
   '处理条件开头：','', '```text\n'+r['condition']['perturbation'][:650]+('\n...' if len(r['condition']['perturbation'])>650 else '')+'\n```','',
   '排序后进入 Prompt 的 Source 开头：','', '```text\nSource: '+' '.join(source[:30])+' ...\n```','',
   '模型真实输出的开头（完整内容另存，没有人工改名或排序）：','', '```text\n'+' '.join(r['output_text'].split()[:40])+'\n```','']
  genes=[]
  for token in r['output_text'].split():
   if token[:1] in ['+','-'] and token[1:] in idx and token[1:] not in [x[1:] for x in genes]:genes.append(token)
   if len(genes)>=12:break
  report += [table(['生成符号','系统角色','控制值','均值预测','MLP 残差','最终预测','LFC'],[[t,role(t[1:]),f(inp['control_expression'][idx[t[1:]]]),f(inp['baseline_expression'][idx[t[1:]]]),f(r['residual'][idx[t[1:]]]),f(r['predicted_expression'][idx[t[1:]]]),f(r['predicted_lfc'][idx[t[1:]]])] for t in genes]),'',
   f"完整链路：[walkthrough_{ds}.md](walkthrough_{ds}.md)；完整向量：[input_{ds}.json](input_{ds}.json)；全基因对账：[walkthrough_{ds}.csv](walkthrough_{ds}.csv)；原始生成：[outputs/{r['condition']['id']}.json](outputs/{r['condition']['id']}.json)。",'']
  if ds=='tahoe':
   report += ['注意：本例 `-MDM2` 最终 MLP 残差却为正，不能用“相对均值与相对控制不同”来解释，因为残差本身已经翻号。这里保留的是官方解析器对重复项的最后写入结果；第 6 节给出了可逐项复算的同类例子。','']
  if ds=='k562':
   fixed=[g for g in ['MYC','NPM1','NCL','PCNA','CDK1','CDKN1A'] if g in idx]
   report += ['MYC 与固定观察指标（不是挑选变化最大的基因）：','',table(['基因','职责','控制值','均值预测','最终预测','LFC'],[[g,role(g),f(inp['control_expression'][idx[g]]),f(inp['baseline_expression'][idx[g]]),f(r['predicted_expression'][idx[g]]),f(r['predicted_lfc'][idx[g]])] for g in fixed]),'']
  with open(ARTIFACT_ROOT/f'walkthrough_{ds}.csv','w') as out:
   w=csv.writer(out);w.writerow(['gene','control','baseline','residual','predicted_expression','predicted_lfc'])
   for i,g in enumerate(r['genes']):w.writerow([g,inp['control_expression'][i],inp['baseline_expression'][i],r['residual'][i],r['predicted_expression'][i],r['predicted_lfc'][i]])
  walk=f"# {title} 完整链路\n\n原始预处理输入向量：[input_{ds}.json](input_{ds}.json)。不是原始测序 count。\n\n## 完整 Prompt（包含 Top-1000 Source 和 Mean Global）\n\n```text\n{r['condition']['prompt']}\n```\n\n## 模型实际吐出的完整序列\n\n```text\n{r['output_text']}\n```\n\n## 全维数值解码\n\n[全部基因逐行对账 CSV](walkthrough_{ds}.csv)，列为 control → baseline → residual → predicted → LFC。\n\n没有舍弃尾部基因：完整数值也在 [原始 JSON](outputs/{r['condition']['id']}.json)。\n"
  (ROOT/f'walkthrough_{ds}.md').write_text(externalize_links(walk))
 drugs=read(ROOT/'drugs.json'); names=[d['name'] for d in drugs]
 report += ['## 2. 同一个 Tahoe 样本上的六方案筛选','', '**本节及后续主对照为 greedy；达到 8192 上限的条目仅是生成前缀的重建，不能当完整连续预测。结束状态逐条标出，官方温度的对照见第 6 节。**','',
 'Source 和数值均值基线完全相同，只改处理条件。全部用 0.5 uM，便于控制变量；相同浓度不等于相同药理效力。除 Panobinostat 沿用官方含立体信息的示例外，本次 PubChem 字段是 ConnectivitySMILES，未编码全部立体异构信息。下表“平均绝对 LFC”量的是整体表达变化，“残差 L2”量的是超出均值预测的部分，两者都不是疗效分数。','',
 table(['药物','结束状态','已知作用入口','平均绝对 LFC','残差 L2','改写基因数','与均值 LFC 的 cosine'],[[d['name'],'截断' if metrics['screen_'+d['name']]['truncated'] else 'EOS',d['role'],f(metrics['screen_'+d['name']]['mean_abs_lfc']),f(metrics['screen_'+d['name']]['residual_l2']),metrics['screen_'+d['name']]['changed_genes'],f(metrics['screen_'+d['name']]['cosine_lfc_to_mean'])] for d in drugs]),'',
 '残差向量两两 cosine：1 表示方向一致，0 接近无关，负值表示相反。比较的是模型增加的特异性部分，而非共同控制背景。','',
 table(['药物']+names,[[a]+[f(pair('screen_'+a,'screen_'+b)['residual_cosine']) for b in names] for a in names]),'',
 '### 固定功能面板：看“哪类工作受到影响”','',
 '面板在运行前固定，采用成员基因的平均 LFC，属于粗略读数，不是通路富集检验，更不是对细胞生死或休眠的直接测量。单基因常有多个作用，不应强行理解成一个唯一功能开关。这里预测 RNA 表达，不是蛋白活性；抑制某种激酶的药物并不必然让该激酶的 RNA 下降。','',
 table(['药物']+list(analysis['panels']),[[name]+[f(metrics['screen_'+name]['panels'][p]['mean_lfc']) for p in analysis['panels']] for name in names]),'',
 '实际业务可以先明确想观察的方向，再从不同输出模式中选少量候选做真实实验；不是按总变化最大选“最好药”。如果从六个候选先选两个，首轮真实条件数可由六减到二，这是工作流示意，不是本实验已证实节省的金额或成功率。','',
 '## 3. 同一条件的浓度梯度','',
 table(['浓度 uM','结束状态','平均绝对 LFC','残差 L2','改写基因数','与 0.5 uM 的残差 cosine'],[[dose,'截断' if metrics[label]['truncated'] else 'EOS',f(metrics[label]['mean_abs_lfc']),f(metrics[label]['residual_l2']),metrics[label]['changed_genes'],f(pair(label,'screen_Panobinostat')['residual_cosine'])] for dose,label in [('0.01','dose_0.01'),('0.1','dose_0.1'),('0.5','screen_Panobinostat'),('5.0','dose_5.0')]]),'',
 '这组只改浓度。模型收到的是文本中的浓度，不是求解药物动力学方程；是否单调、是否出现平台，必须看实测，不能从“大浓度应该更强”反推改写结果。','',
 '## 4. 名称 vs 结构：交叉错配','',
 '分别取 Panobinostat（P）和 Bortezomib（B）的完整输入做参考。去名称保留空字段，去结构同理；错配保持其余字段完全相同。比较生成残差更接近哪一个完整输入。','',
 table(['条件','与完整 P 的 cosine','与完整 B 的 cosine','与 P 的 Top50 Jaccard','与 B 的 Top50 Jaccard'],[[label,f(pair(label,'screen_Panobinostat')['residual_cosine']),f(pair(label,'screen_Bortezomib')['residual_cosine']),f(pair(label,'screen_Panobinostat')['signed_top50_jaccard']),f(pair(label,'screen_Bortezomib')['signed_top50_jaccard'])] for label in ['noname_Panobinostat','noname_Bortezomib','nostructure_Panobinostat','nostructure_Bortezomib','name_Pano_structure_Bort','name_Bort_structure_Pano']]),'',
 '这能测输入字段的控制力。即使结构占主导，也不能据此证明模型理解化学：它可能记住了训练中见过的 SMILES。空字段与冲突字段也是分布外输入，因此反映的是这组探针下的行为，不是普适机制定论。','',
 '## 5. Mean Global：语言提示与数值基线分别消融','',
 '### 只改 Prompt 中的均值序列','',
 '下面的 Stage 2 数值 baseline 始终使用同一个正确基线，只动 Stage 1 看到的字符串。乱序/倒序保留原来的基因集合；source 改成控制序列；other_cell 换成同数据集 cells[1] 的均值预测排序；empty 留空。','',
 table(['条件','残差 cosine 对原始','Top50 Jaccard','残差 RMSE','最终 LFC cosine'],[[label]+[f(pair(label,'screen_Panobinostat')[k]) for k in ['residual_cosine','signed_top50_jaccard','residual_rmse','lfc_cosine']] for label in ['mean_shuffled','mean_reverse','mean_source','mean_other_cell','mean_empty']]),'',
 '### 固定 Stage 1 输出，只换 Stage 2 数值基线','',
 table(['数值变体','最终 LFC cosine 对原始','最终 LFC RMSE','平均绝对 LFC'],[[x['label'],f(x['lfc_cosine']),f(x['lfc_rmse']),f(x['mean_abs_lfc'])] for x in analysis['numeric_baseline_ablations']]),'',
 '数值基线会直接加回最终表达，而且作为 MLP 输入改变残差幅度。因而“语言模型对均值文字不敏感”和“完整系统不依赖均值”是两件不同的事。','',
 '## 6. 随机性与性能账单','',
 '主实验使用 greedy 来隔离条件变化；官方建议的 temperature=0.7 另跑三个 Panobinostat 随机抽样和一个 K562 样本，四条在同批使用共同 RNG 种子 1729，批内每行分别抽样。其余 top_k=64、top_p=0.95 沿用 checkpoint 配置。','',
 table(['对照','残差 cosine 对 greedy','Top50 Jaccard','残差 RMSE','文本完全相同'],[[label,f(pair(label,'screen_Panobinostat')['residual_cosine']),f(pair(label,'screen_Panobinostat')['signed_top50_jaccard']),f(pair(label,'screen_Panobinostat')['residual_rmse']),pair(label,'screen_Panobinostat').get('identical_text',True)] for label in ['repeat_greedy','sample_Pano_draw1','sample_Pano_draw2','sample_Pano_draw3']]),'',
 f"模型加载耗时 **{env['load_seconds']:.2f} 秒**，权重设备占用 **{env['model_allocated_gib']:.2f} GiB**。运行使用 PyTorch {env['torch']} / Transformers {env['transformers']}，原生 SDPA。GB10 是统一内存；设备分配与进程 RSS 不应相加当作两块独立内存。",'',
 table(['编号','条件','输入 token','输出 token','批大小','整批秒数','设备分配峰值 GiB','EOS'],[[r['condition']['id'],r['condition']['label'],r['input_tokens'],r['output_tokens'],r['batch_size'],f"{r['batch_seconds']:.2f}",f"{r['gpu_peak_allocated_gib']:.2f}",r['terminated_eos']] for r in results]),'',
 '同批条件的耗时和内存峰值共用一次测量，不能逐行相加，也不能把整批耗时宣称为单条独占时延。本次采样也为并行批次，不据此声称已测单条独占时延。首次加载尝试因可选 kernels 依赖检查失败，随后关闭该加速路径重载；失败日志保留，未伪造为完成推理。','',
 '### 输出完整性与重复符号','',
 table(['条件','正常 EOS','重复出现次数','同时有正负号的基因数','未识别项'],[[m['label'],m['terminated_eos'],m['duplicate_count'],m['sign_conflict_genes'],m['invalid_count']] for m in analysis['metrics'].values()]),'',
 '严格沿用官方重建逻辑，没有替模型删除重复项：先分别按上下调序列排名，再写回基因槽位；重复索引最后一次写入覆盖前面的值，同时出现正负号的基因最终由后处理的 down 列表覆盖。这是参考代码的处理方式，不应把输出误称为无矛盾的基因集合。达到长度上限的变体只作为异常响应诊断，它的 MLP 长度特征与数值不是完整生成的最终值。','',
 '被解析器过滤不一定是乱码：官方采样 K562 的 `+HLA-B`、`+MEGF11`、`+STRA6` 是基因符号，但不在该数据集的输出基因列表内，参考代码会丢弃。greedy K562 还出现了 `functional` 等非目标词项。','',
 '具体例子：greedy K562 中 `-WDR43` 出现四次，按各自排名解码的残差依次约为 −0.947、−0.043、−0.020、+0.0575，最后一次覆盖了前面三次。原始证据见 `decoder_trace_WDR43.json`。这说明长尾重复会改变连续数值，而且 MLP 没有把正负方向写成严格数学约束。','',
 '### 固定前缀复核：排除长尾长度的影响','',
 '这是看到截断后补做的后处理审计：每个条件固定取前 50 个 up 和前 50 个 down，重新解码。它故意改变了官方解码输入，所以只用来核对前部模式，不作为正式完整表达预测，也不能用它否定真实响应涉及的基因数量差异。','',
 table(['条件A','条件B','固定前缀残差 cosine'],[[a,b,f(pp(a,b)['residual_cosine'])] for a,b in [('repeat_greedy','screen_Panobinostat'),('noname_Panobinostat','screen_Panobinostat'),('name_Pano_structure_Bort','screen_Bortezomib'),('name_Pano_structure_Bort','screen_Panobinostat'),('name_Bort_structure_Pano','screen_Panobinostat'),('name_Bort_structure_Pano','screen_Bortezomib'),('mean_source','screen_Panobinostat'),('mean_reverse','screen_Panobinostat'),('mean_shuffled','screen_Panobinostat'),('mean_other_cell','screen_Panobinostat'),('mean_empty','screen_Panobinostat')]]),'',
 table(['浓度 uM','固定前缀残差 L2','固定前缀平均绝对 LFC'],[[dose,f(prefix['metrics'][label]['residual_l2']),format(prefix['metrics'][label]['mean_abs_lfc'],'.6f')] for dose,label in [('0.01','dose_0.01'),('0.1','dose_0.1'),('0.5','screen_Panobinostat'),('5.0','dose_5.0')]]),'',
 '## 7. 复现与文件索引','',
 '- `run.sh`：继续/复现入口；自动跳过已完成结果。\n- `run_experiments.py`：模型加载、全部条件、生成、官方 MLP 数值重建。\n- `prepare_drugs.py` / `drugs.json`：PubChem 结构来源及原始 API 返回。\n- `EXPERIMENT_PLAN.md`：运行前固定设计与边界。\n- `manifest.json`：条件编号和揭盲标签。\n- `outputs/Cxx_prompt.txt`、`outputs/Cxx.json`：完整 Prompt、原始生成 token/text、全维数值和性能。\n- `analyze.py` / `analysis.json`：固定面板、全部两两对比、数值基线消融。\n- `prefix_audit.py` / `prefix_audit.json`：固定前缀的后处理复核。\n- `input_tahoe.json` / `input_k562.json`：原始官方预处理向量。\n- `walkthrough_*.md` / `walkthrough_*.csv`：完整输入到输出的直观对账。\n- `memory_samples.jsonl`、`environment.json`、`environment_notes.md`：运行环境与统一内存记录。\n- `sources/README.md`：本次使用的官方代码与说明快照。','',
 '```bash\ncd /home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/cellgemma-demo-20261204\n./run.sh\n```','',
 '## 来源','',
 '- [Google CellGemma 官方模型卡与示例代码](https://huggingface.co/google/cellgemma-e4b)：管线与示例输入，固定 snapshot `'+env['model_snapshot']+'`。\n- 药物结构的具体 PubChem API URL 与返回内容见 `drugs.json`。\n- 基因功能注释来源与原始摘要见 `gene_annotations.json`，功能解释只用于阅读输出，不参与模型计算。\n- 药物作用类别参照 [BfArM 机制分类](https://www.bfarm.de/SharedDocs/Downloads/DE/BfArM/Europa/infothek_uebersicht-wirkmechanismus.pdf?__blob=publicationFile)、[NCI CanMED](https://seer.cancer.gov/oncologytoolbox/canmed/ndconc/?ordering=publishedmajorclass&p=15&page=352) 与 [DailyMed Bortezomib](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?audience=consumer&setid=c40e6a28-d577-43d4-bca6-bef28da1d580)。','']
 conclusions=ROOT/'CONCLUSIONS.md'
 if conclusions.exists():
  report.insert(4,'\n\n'.join(conclusions.read_text().split('\n\n')[:2])+'\n')
  report += ['## 实测判定','','\n\n'.join(conclusions.read_text().split('\n\n')[2:])]
 (ROOT/'REPORT.md').write_text(externalize_links('\n'.join(report)))
 print('Wrote REPORT.md')
if __name__=='__main__': main()
