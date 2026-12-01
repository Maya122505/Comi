// Tab-local drafts. Never store credentials or replay a submit action.
const prefix='mamplan:draft:v1:';
let owner='guest',generation=0,warned=false;
const bindings=new Set();
function warning(){if(warned)return;warned=true;const p=document.createElement('p');p.className='workspace-notice';p.setAttribute('role','alert');p.textContent='Trình duyệt chưa thể giữ bản nháp. Nếu tải lại trang, thông tin chưa lưu có thể bị mất.';(document.querySelector('#main-content')||document.body).prepend(p);}
export function setDraftOwner(account){const next=account?`${account.vaiTro}:${account.maTaiKhoan}`:'guest';if(next!==owner){owner=next;generation++;}}
export function clearDrafts(){generation++;try{for(const key of Object.keys(sessionStorage))if(key.startsWith(prefix))sessionStorage.removeItem(key);}catch{warning();}}
export function draft(scope){const who=owner,epoch=generation,key=prefix+who+':'+scope;return {
 read(){if(who!==owner||epoch!==generation)return null;try{const data=JSON.parse(sessionStorage.getItem(key)||'null');return data&&data.version===1?data.value:null;}catch{return null;}},
 write(value){if(who!==owner||epoch!==generation)return;try{sessionStorage.setItem(key,JSON.stringify({version:1,value}));}catch{warning();}},
 clear(){try{sessionStorage.removeItem(key);}catch{warning();}},
};}
function controls(form){const seen=new Map();return [...form.querySelectorAll('input,select,textarea')].filter(el=>!el.readOnly&&el.type!=='hidden'&&el.type!=='file'&&el.type!=='password'&&!/password|secret|csrf|token|show-password/i.test(el.name||el.id||'')).map(el=>{const base=JSON.stringify([el.name||el.id||el.getAttribute('aria-label')||el.tagName,el.type,['checkbox','radio'].includes(el.type)?el.value:'']);const index=seen.get(base)||0;seen.set(base,index+1);return {el,key:base+':'+index};});}
function snapshot(form){return controls(form).map(({el,key})=>({key,value:el.value,checked:el.checked}));}
export function bindDraft(form,scope,{meta={},extra=()=>null,restoreExtra=()=>{},afterRestore=()=>{}}={}){
 const store=draft(scope),saved=store.read();let restoring=true,stopped=false;
 const save=()=>{if(!form.isConnected){bindings.delete(save);return;}if(!stopped&&!restoring)store.write({meta,fields:snapshot(form),extra:extra(),pending:Boolean(form.querySelector('button.auth-primary:disabled'))});};
 const clear=()=>{stopped=true;bindings.delete(save);store.clear();};
 if(saved){if(saved.pending){const p=document.createElement('p');p.className='workspace-notice';p.textContent='Yêu cầu trước có thể đã được xử lý. Hãy kiểm tra dữ liệu đã lưu trước khi gửi lại.';form.prepend(p);}restoreExtra(saved.extra);const pending=Array.isArray(saved.fields)?[...saved.fields]:[];
  const apply=()=>{for(let i=pending.length-1;i>=0;i--){const item=pending[i],found=controls(form).find(c=>c.key===item.key);if(!found)continue;const el=found.el;if(el.tagName==='SELECT'&&![...el.options].some(o=>o.value===item.value))continue;
    if(['checkbox','radio'].includes(el.type)){if(el.checked!==Boolean(item.checked)){el.checked=Boolean(item.checked);if(el.type!=='radio'||el.checked)el.dispatchEvent(new Event('change',{bubbles:true}));}}
    else if(el.value!==String(item.value??'')){el.value=String(item.value??'');el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));}pending.splice(i,1);}};
  // Restore dependencies (ingredient -> units, diet -> calendar) in DOM order.
  pending.reverse();apply();let attempts=0;
  const finish=()=>{apply();if(pending.length&&++attempts<40&&form.isConnected){requestAnimationFrame(finish);return;}restoring=false;afterRestore();if(!pending.length)save();};requestAnimationFrame(finish);
 }else{restoring=false;save();}
 bindings.add(save);form.addEventListener('input',save);form.addEventListener('change',save);
 return {save,clear,store,saved};
}
function saveAll(){for(const save of bindings)save();}
document.addEventListener('click',()=>queueMicrotask(saveAll));
window.addEventListener('pagehide',saveAll);
