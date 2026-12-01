'use client';
import {Target, Plus} from 'lucide-react';
type Props={goal?:{id:number;amount:string|number};balance:number;unpaidEMIs:number;month:string;money:(amount:number)=>string;onEdit:()=>void;onDelete?:()=>void};
export default function IncomeGoalCard({goal,balance,unpaidEMIs,month,money,onEdit,onDelete}:Props){
 const target=Number(goal?.amount||0);
 const remaining=Math.max(0,target-balance);
 const percent=target>0?Math.min(100,Math.max(0,balance)/target*100):0;
 return <section className="card income-goal-card">
  <div className="card-heading"><div className="income-goal-heading"><span className="section-icon"><Target/></span><div><h2>Monthly income goal</h2><p>{month} · New net income since goal creation</p></div></div><button className="secondary" onClick={onEdit}>{!goal&&<Plus size={16}/ >}{goal?'Edit goal':'Set income goal'}</button></div>
  {goal?<><div className="income-goal-values"><div><span>Net earned since goal creation</span><strong>{money(balance)}</strong></div><div><span>New net income target</span><strong>{money(target)}</strong></div><div><span>{remaining===0?'Above your target':'Additional income needed'}</span><strong className="positive">{money(remaining===0?Math.max(0,balance-target):remaining)}</strong></div></div>
  <div className="progress" role="progressbar" aria-label="New net income toward goal" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)}><div style={{width:percent+'%'}}/></div>
  <div className="split"><span className="tag">{remaining===0?'Goal reached':balance<0?'Recover the shortfall':'Building toward your goal'}</span><strong>{Math.round(percent)}% reached</strong></div>
  <p className="hint">Progress = income − expenses − paid EMIs recorded after goal creation, within this month. Your previous balance and changes to older records are excluded. The additional income estimate assumes no more spending. {unpaidEMIs>0?`${money(unpaidEMIs)} in unpaid EMI commitments is not yet deducted.`:'No unpaid EMI commitments in this month.'} A goal does not reserve or move money.</p>
  {onDelete&&<button className="text-btn danger" onClick={onDelete}>Remove goal</button>}</>:<p className="hint">Set how much new net income you want to build this month. Your goal starts at zero; only activity recorded afterward counts. Editing a goal keeps its starting point.</p>}
 </section>;
}
