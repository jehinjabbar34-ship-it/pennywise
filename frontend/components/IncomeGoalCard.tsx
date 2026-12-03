'use client';
import {Target, Plus} from 'lucide-react';
type Mini={id:number;name:string;amount:string|number};
type Props={miniGoals?:Mini[];onMiniAdd?:()=>void;onMiniEdit?:(mini:Mini)=>void;onMiniDelete?:(mini:Mini)=>void;goal?:{id:number;amount:string|number};balance:number;month:string;money:(amount:number)=>string;onEdit:()=>void;onDelete?:()=>void};
export default function IncomeGoalCard({goal,balance,month,money,onEdit,onDelete,miniGoals=[],onMiniAdd,onMiniEdit,onMiniDelete}:Props){
 const target=Number(goal?.amount||0);
 const remaining=Math.max(0,target-balance);
 const percent=target>0?Math.min(100,Math.max(0,balance)/target*100):0;
 return <section className="card income-goal-card">
  <div className="card-heading"><div className="income-goal-heading"><span className="section-icon"><Target/></span><div><h2>Monthly income goal</h2><p>{month}</p></div></div><button className="secondary" onClick={onEdit}>{!goal&&<Plus size={16}/ >}{goal?'Edit goal':'Set income goal'}</button></div>
  {goal?<><div className="income-goal-values"><div><span>Net earned since goal creation</span><strong>{money(balance)}</strong></div><div><span>{remaining===0?'Above your target':'Additional income needed'}</span><strong className="positive">{money(remaining===0?Math.max(0,balance-target):remaining)}</strong></div><div><span>New net income target</span><strong>{money(target)}</strong></div></div>
  <div className="progress" role="progressbar" aria-label="New net income toward goal" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)}><div style={{width:percent+'%'}}/></div>
  <div className="split"><span className="tag">{remaining===0?'Goal reached':balance<0?'Recover the shortfall':'Building toward your goal'}</span><strong>{Math.round(percent)}% reached</strong></div>
  {onMiniAdd&&<div className="mini-goals"><div className="split"><h3>Mini income goals</h3><button className="secondary" onClick={onMiniAdd}><Plus size={16}/>Add mini goal</button></div>
  {miniGoals.length?<div className="mini-goal-grid">{[...miniGoals].sort((a,b)=>a.id-b.id).map((mini,index,all)=>{
    const previous=all.slice(0,index).reduce((sum,m)=>sum+Number(m.amount),0);
    const earned=Math.min(Number(mini.amount),Math.max(0,balance-previous));
    const progress=earned/Number(mini.amount)*100;
    return <article className="mini-goal" key={mini.id}><div className="split"><h4>{mini.name}</h4><span className="tag">{progress>=100?'Reached':earned>0?'In progress':'Upcoming'}</span></div><div className="mini-goal-values"><div><span>Net earned</span><strong>{money(earned)}</strong></div><div><span>Additional income needed</span><strong className="positive">{money(Number(mini.amount)-earned)}</strong></div><div><span>New net income target</span><strong>{money(Number(mini.amount))}</strong></div></div><div className="progress" role="progressbar" aria-label={mini.name} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress)}><div style={{width:progress+'%'}}/></div><div className="action-row"><button className="text-btn" onClick={()=>onMiniEdit?.(mini)}>Edit</button><button className="text-btn danger" onClick={()=>onMiniDelete?.(mini)}>Remove</button><strong className="mini-goal-percent">{Math.round(progress)}% reached</strong></div></article>;
  })}</div>:<p className="hint">Break your main goal into smaller milestones. New net income fills them in the order you add them.</p>}
  <p className="hint">{money(Math.max(0,target-miniGoals.reduce((sum,m)=>sum+Number(m.amount),0)))} of your main target is not assigned to mini goals. Progress follows the main goal’s starting point and counts daily income minus expenses. EMI changes do not affect progress.</p></div>}
  {onDelete&&<button className="text-btn danger" onClick={onDelete}>Remove goal</button>}</>:<p className="hint">Set how much new net income you want to build this month. Your goal starts at zero; only daily income minus expenses recorded afterward counts. EMI changes do not affect progress. Editing a goal keeps its starting point.</p>}
 </section>;
}
