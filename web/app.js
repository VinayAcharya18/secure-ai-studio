"use strict";
const API_BASE = "/api"; // Same-origin, public configuration; no private logic or credentials.
let token = null, pendingKey = null, pendingPrompt = null;
const $=id=>document.getElementById(id);
function message(text){$("message").textContent=text;}
async function api(path,method="GET",body=null,extra={}){
  const headers={...extra};if(token)headers.Authorization="Bearer "+token;
  if(body!==null)headers["Content-Type"]="application/json";
  const r=await fetch(API_BASE+path,{method,headers,body:body===null?undefined:JSON.stringify(body)});
  if(r.status===401&&token){token=null;show(false);}
  if(!r.ok){let error;try{error=(await r.json()).detail;}catch{}throw Error(typeof error==="string"?error:"Request failed ("+r.status+")");}
  return r.json();
}
function show(loggedIn){$("auth").hidden=loggedIn;$("workspace").hidden=!loggedIn;$("account").hidden=!loggedIn;}
function creds(){return {email:$("email").value,password:$("password").value};}
async function solveChallenge(challenge){
  for(let proof=0;proof<10000000;proof++){
    const hash=new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(challenge+":"+proof)));
    if(hash[0]===0&&hash[1]<16)return proof;
  }throw Error("Challenge could not be solved");
}
async function signIn(){const r=await api("/login","POST",creds());token=r.access_token;$("password").value="";show(true);message("");await refresh();}
$("authform").addEventListener("submit",async e=>{e.preventDefault();try{await signIn();}catch(err){message(err.message);}});
$("register").addEventListener("click",async()=>{if(!$("authform").reportValidity())return;$("register").disabled=true;try{
  message("Checking registration challenge…");const c=await api("/challenge");
  await api("/register","POST",{...creds(),challenge:c.challenge,proof:await solveChallenge(c.challenge)});await signIn();
}catch(err){message(err.message);}finally{$("register").disabled=false;}});
$("logout").addEventListener("click",async()=>{try{await api("/logout","POST");}catch{}token=null;pendingKey=null;pendingPrompt=null;show(false);message("Signed out.");});
async function refresh(){if(!token)return;const me=await api("/me");$("credits").textContent=me.available+" available · "+me.reserved+" reserved";
 const {jobs}=await api("/jobs");$("jobs").replaceChildren();
 if(!jobs.length){$("jobs").textContent="No generations yet.";return;}
 for(const job of jobs){const row=document.createElement("div");row.className="job";const label=document.createElement("div");label.textContent=job.id.slice(0,8);const small=document.createElement("small");small.textContent=new Date(job.created*1000).toLocaleString()+" · Attempt "+job.attempt;label.append(small);row.append(label);const tag=document.createElement("span");tag.className="tag "+job.status;tag.textContent=job.status;row.append(tag);
 if(job.status==="succeeded"){const button=document.createElement("button");button.className="ghost";button.textContent="Download";button.addEventListener("click",async()=>{try{const r=await api("/jobs/"+job.id+"/download");const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="simulation.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(err){message(err.message);}});row.append(button);} $("jobs").append(row);}
}
$("generate").addEventListener("submit",async e=>{e.preventDefault();const button=e.submitter;button.disabled=true;const prompt=$("prompt").value;if(pendingPrompt!==prompt){pendingKey=crypto.randomUUID();pendingPrompt=prompt;}try{const r=await api("/generate","POST",{prompt},{"Idempotency-Key":pendingKey});message("Job accepted: "+r.job_id);pendingKey=null;pendingPrompt=null;$("prompt").value="";await refresh();}catch(err){message(err.message);}finally{button.disabled=false;}});
$("refresh").addEventListener("click",()=>refresh().catch(e=>message(e.message)));
setInterval(()=>{if(token)refresh().catch(e=>message(e.message));},5000);
