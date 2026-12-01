/* Page de pilotage de Dydy, l'agent d'intégration GTB.
   Source des données : la base partagée de la page (capacité db), écrite par les agents
   à chaque passage et par l'équipe depuis cette page (réponses, validations, pause).
   Sans base (aperçu hors connexion), la page affiche les exemples embarqués. */

const STEPS=[
  ["Détection","Bastion, Odoo"],["Analyse","Drive, devis, variables"],["Validation 1","Périmètre et variables"],
  ["Import","Variables dans le module"],["Validation 2","Maquettes"],["Construction","Designer"],
  ["Vérification","Contrôle global"],["Déploiement","Par un humain"]
];
const COLS=[
  {id:"analyse",titre:"En cours d'analyse",desc:"L'agent lit le module, Odoo et le dossier client."},
  {id:"valider",titre:"Analysé, à valider",desc:"Rapport prêt. Le responsable du projet valide."},
  {id:"integration",titre:"En intégration",desc:"L'agent importe et construit dans le Designer."},
  {id:"verifier",titre:"À vérifier et déployer",desc:"Vérification globale faite. Un humain déploie."},
  {id:"bloque",titre:"Bloqué, en attente de réponse",desc:"Une question bloquante attend votre réponse."}
];
const VALIDATIONS={2:{label:"Valider le périmètre et lancer l'import",suivante:3,nom:"Validation 1 : périmètre et variables"},
                   4:{label:"Valider les maquettes et construire",suivante:5,nom:"Validation 2 : maquettes"}};

/* ---------------------------------------------------------------- état */
const state={source:"chargement",projets:[],histo:[],reponses:[],meta:null,reglages:{},pieces:{},assets:null,mcp:null,conso:[],outils:[],couts:{},filtreOutils:"tous",pieceOutil:null,filtre:"tous",editing:false,vue:"equipe",
             db:null,user:null,moi:{id:null,nom:""},noms:{}};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const P=id=>state.projets.find(p=>p.id===id);
const openQ=p=>(p.questions||[]).filter(q=>q.reponse==null);
const blockQ=p=>openQ(p).filter(q=>q.bloquante);
const norm=s=>String(s||"").normalize("NFKD").replace(/[̀-ͯ]/g,"").toLowerCase().trim();
const nomAffiche=n=>({"demo":"vous","collegue-demo":"un collègue"})[n]||n||"personne";
const estAMoi=p=>(p.demo&&p.attribue_a==="demo")||!!state.moi.nom&&!!p.attribue_a&&(norm(p.attribue_a)===norm(state.moi.nom)||norm(state.moi.nom).startsWith(norm(p.attribue_a)+" ")||norm(p.attribue_a).startsWith(norm(state.moi.nom)+" "));
function colOf(p){
  if(blockQ(p).length)return"bloque";
  if(p.etape<=1)return"analyse";
  if(p.etape===2||p.etape===4)return"valider";
  if(p.etape===3||p.etape===5)return"integration";
  return"verifier";
}
function maintenant(){const d=new Date(),z=n=>String(n).padStart(2,"0");return `${z(d.getDate())}/${z(d.getMonth()+1)}/${d.getFullYear()} ${z(d.getHours())}:${z(d.getMinutes())}`}
const tri=d=>{const m=/^(\d\d)\/(\d\d)\/(\d{4}) (.*)$/.exec(d||"");return m?`${m[3]}/${m[2]}/${m[1]} ${m[4]}`:(d||"")};
const courte=d=>{const m=/^(\d\d\/\d\d)\/\d{4} (.*)$/.exec(d||"");return m?`${m[1]} ${m[2]}`:(d||"")};

/* --------------------------------------------- chargement des documents */
function charger(ops){
  const par={projets:[],historique:[],reponses:[],meta:[]};
  ops.forEach(o=>par[o.collection]?.push({id:o.doc_id,...o.data}));
  return par;
}
function appliquer(par){
  state.projets=par.projets.map(p=>({...p,etape:Number(p.etape)||0,questions:p.questions||[],sources:p.sources||[]}))
    .sort((a,b)=>a.nom.localeCompare(b.nom,"fr"));
  state.histo=par.historique.slice().sort((a,b)=>(b.tri||tri(b.date)).localeCompare(a.tri||tri(a.date)));
  state.reponses=par.reponses;
  state.meta=par.meta.find(m=>m.id==="scan")||null;
  state.couts=par.meta.find(m=>m.id==="couts")||state.couts||{};
}
let toastT;
function toast(msg){let t=document.querySelector(".toast");if(!t){t=document.createElement("div");t.className="toast";t.setAttribute("role","status");document.body.appendChild(t)}t.textContent=msg;t.hidden=false;clearTimeout(toastT);toastT=setTimeout(()=>t.hidden=true,3200)}

/* -------------------------------------------------------- écritures */
const peutEcrire=()=>state.source==="base";
async function ecrireProjet(p,patch,evenement){
  if(!peutEcrire()){Object.assign(p,patch);if(evenement)state.histo.unshift({date:maintenant(),projet:p.id,texte:evenement,humain:true,par:state.moi.nom||"vous"});route();return true}
  try{
    await state.db.doc(`projets/${p.id}`).update({...patch,maj:maintenant()});
    if(evenement){const date=maintenant();await state.db.collection("historique").add({date,tri:tri(date),projet:p.id,texte:evenement,humain:true,par:state.moi.nom||null,par_id:state.moi.id})}
    return true;
  }catch(e){toast(e?.code==="not_granted"?"Vous n'avez pas le droit de modifier cette page. Demandez l'accès en écriture.":"Enregistrement impossible. Réessayez dans un instant.");return false}
}

/* ------------------------------------------------------------- activité */
let simTick=0;
function etat(p){
  if(p.pause)return{type:"pause"};
  if(blockQ(p).length)return{type:"wait",txt:"En attente de vos réponses"};
  if(VALIDATIONS[p.etape])return{type:"wait",txt:"En attente de votre validation"};
  if(p.etape>=6)return{type:"wait",txt:"En attente du déploiement par un humain"};
  const t=tacheCourante(p);
  if(t)return{type:"work",txt:`${p.construction.equipement_en_cours||""} : ${t.texte.charAt(0).toLowerCase()+t.texte.slice(1)}`};
  if(p.activite)return{type:"work",txt:p.activite};
  return{type:"wait",txt:"Reprend au prochain passage de l'agent"};
}
/* Les exemples (demo) animent leur construction pour la présentation ; un vrai projet
   affiche exactement l'état écrit par l'agent. */
function taches(p){
  const c=p.construction;if(!c?.taches)return null;
  if(!(p.demo&&c.simulation))return c.taches;
  const n=c.taches.length,k=simTick%(n+3);
  return c.taches.map((t,i)=>({...t,statut:i<k?"fait":i===k?"en_cours":"a_faire"}));
}
function tacheCourante(p){const t=taches(p);return t?t.find(x=>x.statut==="en_cours"):null}

const PAUSE_SVG=`<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><rect x="2" y="1.5" width="2.6" height="9" rx=".6" fill="currentColor"/><rect x="7.4" y="1.5" width="2.6" height="9" rx=".6" fill="currentColor"/></svg>`;
const PLAY_SVG=`<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.6v8.8L10.4 6z" fill="currentColor"/></svg>`;
const ICON={ok:"✓",miss:"!",wait:""};

/* ---------------------------------------------------------------- vues */
function header(view){
  const nq=state.projets.reduce((n,p)=>n+openQ(p).length,0);
  const tab=(h,l)=>`<a href="#${h}" ${view===h?'aria-current="page"':""}>${l}</a>`;
  const badge=state.source==="base"?(state.projets.some(p=>p.demo)?"Exemples · base partagée":"Base partagée"):state.source==="chargement"?"Chargement…":"Aperçu · exemples";
  return `<header class="top"><div class="wrap toprow">
    <div class="brand"><div class="mark" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M3 14c3 0 3-10 6-10s3 10 6 10" stroke="#EEECF1" stroke-width="1.8" stroke-linecap="round"/></svg></div>
      <div><h1>Dydy <span class="mono" style="font-size:12px;font-weight:400;color:var(--t-60)">v${esc(VERSION)}</span><small>Detect · Yield · Design · You decide — l'agent d'intégration GTB</small></h1></div></div>
    <nav class="tabs" aria-label="Sections">${tab("projets","Projets")}${tab("questions",`Questions ${nq?`<span class="badge">${nq}</span>`:""}`)}${tab("outils","Outils")}${tab("consommation","Consommation")}${tab("historique","Historique")}${tab("reglages","Réglages")}</nav>
    <span class="demo">${badge}</span>
  </div></header>`;
}

function card(p){
  const chips=p.sources.slice(0,3).map(s=>`<span class="chip ${s.statut==="ok"?"ok":s.statut==="miss"?"miss":""}">${s.statut==="ok"?"✓":s.statut==="miss"?"!":"…"} ${esc(s.nom)}</span>`).join("");
  const nq=openQ(p).length,e=etat(p);
  const action=VALIDATIONS[p.etape]?(p.etape===2?"Validation 1 à donner":"Validation 2 à donner"):p.etape>=6?"Déploiement à faire":"";
  return `<div class="card ${p.pause?"paused":""}">
    <div class="cardtop"><div><h3><a href="#p-${esc(p.id)}">${esc(p.nom)}</a></h3><div class="sub">Attribué à ${esc(nomAffiche(p.attribue_a))} · <span class="mono">${esc(p.module)}</span></div></div>
      <div class="ctrls">${e.type==="work"?`<span class="spin" role="img" aria-label="L'agent travaille"></span>`:""}<button class="pausebtn" data-pause="${esc(p.id)}" aria-pressed="${!!p.pause}" title="${p.pause?"Reprendre":"Mettre en pause"}" aria-label="${p.pause?"Reprendre":"Mettre en pause"} ${esc(p.nom)}">${p.pause?PLAY_SVG:PAUSE_SVG}</button></div></div>
    ${e.type==="pause"?"":`<div class="activity ${e.type}" data-act="${esc(p.id)}"><span class="${e.type==="work"?"dots":""}">${esc(e.txt)}</span></div>`}
    <div class="checks">${p.pause?`<span class="pausedtag">En pause : l'agent ne travaille pas sur ce projet</span>`:(action?`<span class="chip need">${action}</span>`:"")+chips}</div>
    <div class="progress" aria-label="Avancement ${p.progression||0} %"><i style="width:${p.progression||0}%"></i></div>
    <div class="cardfoot"><span title="${esc(STEPS[p.etape][0])}">Étape ${p.etape+1}/8</span>
      <a class="qtab ${nq?"has":""}" href="#q-${esc(p.id)}">${nq?`Questions <span class="badge">${nq}</span>`:"Pas de questions"}</a></div>
  </div>`;
}

function viewProjets(){
  if(state.source==="chargement")return `<main class="wrap"><div class="allok" style="margin-top:32px">Chargement des projets…</div></main>`;
  const mes=state.projets.filter(estAMoi);
  const vue=mes.length?state.vue:"equipe";
  const vus=vue==="moi"?mes:state.projets;
  const byCol={};COLS.forEach(c=>byCol[c.id]=[]);vus.forEach(p=>byCol[colOf(p)].push(p));
  const cols=COLS.filter(c=>byCol[c.id].length);
  const actifs=state.projets.filter(p=>!p.pause).length,nq=state.projets.reduce((n,p)=>n+openQ(p).length,0);
  const m=state.meta;
  return `<main class="wrap">
   <div class="scans">
    <div class="scan"><span class="eyebrow">Bastion</span><b>${m?m.nb_modules:"—"}</b><span class="muted">${m?`modules · scan du ${esc(courte(m.dernier_scan))}`:"pas encore de scan"}</span></div>
    <div class="scan"><span class="eyebrow">Projets</span><b>${state.projets.length}</b><span class="muted">suivis par les agents</span></div>
    <div class="scan"><span class="eyebrow">Agents</span><b>${actifs} / ${state.projets.length}</b><span class="muted">projets actifs · ${state.projets.length-actifs} en pause</span></div>
    <div class="scan"><span class="eyebrow">Questions</span><b>${nq}</b><span class="muted">en attente de réponse</span></div>
   </div>
   <div class="scanbar"><span class="muted">Mon agent : ${esc(resumeHoraire(mesReglages()))}. <a href="#reglages">Régler</a></span>
     <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><div class="filters" style="margin:0" role="group" aria-label="Projets affichés">${state.moi.nom||state.projets.some(p=>p.demo)?`<button data-vue="moi" aria-pressed="${vue==="moi"}">Mes projets (${mes.length})</button>`:""}<button data-vue="equipe" aria-pressed="${vue==="equipe"}">Toute l'équipe (${state.projets.length})</button></div><button class="btn sm" id="scanNow">Scanner maintenant</button></div></div>
   ${cols.length?`<div class="board" style="grid-template-columns:repeat(${cols.length},minmax(0,1fr))">
    ${cols.map(c=>`<section class="col ${c.id==="bloque"?"alert":""}" aria-labelledby="h-${c.id}">
      <div class="colhead"><h2 id="h-${c.id}">${c.titre}</h2><span class="count">${byCol[c.id].length}</span></div>
      <div class="coldesc">${c.desc}</div>${byCol[c.id].map(card).join("")}</section>`).join("")}
   </div>`:`<div class="allok">Aucun projet pour l'instant. Les projets apparaissent au premier passage d'un agent, dès qu'un module correspond à un projet CSM d'Odoo.</div>`}
  </main>`;
}

function stepper(p){
  return `<div class="stepper" role="list">${STEPS.map((s,i)=>`<div role="listitem" class="step ${i<p.etape?"done":i===p.etape?"now":""}"><span>${String(i+1).padStart(2,"0")}</span>${s[0]}<br><span style="font-family:var(--f-texte)">${s[1]}</span></div>`).join("")}</div>`;
}
function sourcesPanel(p){
  return `<div class="panel"><h3>Ce que l'agent a trouvé</h3><ul class="srclist">${p.sources.map(s=>`<li><span class="ic ${esc(s.statut)}" aria-label="${s.statut==="ok"?"trouvé":s.statut==="miss"?"manquant":"en cours"}">${ICON[s.statut]||""}</span><div><b>${esc(s.nom)}</b><small>${esc(s.detail)}</small></div></li>`).join("")}</ul></div>`;
}
function actionsPanel(p){
  const v=VALIDATIONS[p.etape],nb=blockQ(p).length,e=etat(p);
  const edit=state.editing?`<div class="field"><label for="modif">Ce que l'agent doit changer dans le rapport</label>
      <textarea id="modif" placeholder="Ex. : ne pas intégrer le compteur d'énergie, la zone 4 est la salle Debussy…"></textarea>
      <div class="row"><button class="btn primary sm" id="sendModif">Envoyer à l'agent</button><button class="btn sm" id="cancelModif">Annuler</button></div></div>`:"";
  return `<div class="panel actions"><h3>${v?"Votre décision":"Avancement"}</h3>
    ${e.type==="work"?`<div class="livebox"><span class="spin" role="img" aria-label="L'agent travaille"></span><div class="activity" data-act="${esc(p.id)}"><span class="dots">${esc(e.txt)}</span></div></div>`:""}
    ${p.pause?`<p class="note" style="margin:0">Projet en pause : l'agent ne travaille pas dessus.</p>`:""}
    ${v?`<p class="who" style="margin:0">Réservé au responsable du projet${p.responsable?` (${esc(p.responsable)})`:""}. Votre nom est enregistré avec la validation.</p>
      ${nb?`<p class="note q" style="margin:0">${nb} question${nb>1?"s":""} bloquante${nb>1?"s":""} à répondre avant de valider. <a href="#q-${esc(p.id)}">Voir</a></p>`:""}
      <div class="row"><button class="btn primary" id="valider" ${nb||p.pause?"disabled":""}>${v.label}</button><button class="btn" id="modifier">Modifier</button></div>${edit}`
     :`${e.type!=="work"?`<p class="muted" style="margin:0">${esc(e.txt||"")}</p>`:""}<div class="progress"><i style="width:${p.progression||0}%"></i></div><span class="muted">${p.progression||0} %${p.maj?` · mis à jour le ${esc(courte(p.maj))}`:""}</span>`}
    ${(()=>{const j=jetonsDuProjet(p.id);return j.passages?`<p class="muted" style="margin:0;font-size:13px">Jetons consommés : <b style="color:var(--gtb-texte)">${jetonsCourt(j.total)}</b> sur ${j.passages} passage${j.passages>1?"s":""}${coutDe({total:0})!==null?` · environ ${euros(state.conso.filter(c=>(c.projets||[]).includes(p.id)).reduce((s,c)=>s+(coutDe(c.jetons)||0)/(c.projets.length||1),0))}`:""}. <a href="#consommation">Détail</a></p>`:""})()}
    <div class="row"><button class="btn sm" id="pauseOne">${p.pause?"Reprendre ce projet":"Mettre en pause"}</button></div>
  </div>`;
}

function rapportVue(R){
  return `<div class="report">
   <div class="rsec"><span class="eyebrow">Rapport d'analyse</span><h3 style="font-size:20px">Ce que je vais faire, et pourquoi</h3><p class="lede">${esc(R.resume)}</p></div>
   <div class="rsec"><h4>Équipements à intégrer</h4>
   ${(R.equipements||[]).map((e,i)=>`<details class="equip" ${i===0?"open":""}><summary><h5>${esc(e.nom)}</h5><span class="tw">${esc(e.garde)} · ${esc(e.src)}</span></summary>
     <div class="ebody">
      <dl class="kv"><dt>Modèle d'objet</dt><dd>${esc(e.mo)}</dd><dt>Pourquoi cet équipement</dt><dd>${esc(e.pourquoi)}</dd></dl>
      <div class="tablewrap"><table><thead><tr><th>Variable</th><th>Type</th><th>Accès</th><th>Rôle dans le modèle</th><th>Utilisation</th></tr></thead>
       <tbody>${(e.vars||[]).map(v=>`<tr><td class="mono">${esc(v[0])}</td><td>${esc(v[1])}</td><td class="rw"><span class="tag ${v[2]==="L/E"?"solid":""}">${v[2]==="L/E"?"Lecture écriture":"Lecture seule"}</span></td><td>${esc(v[3])}</td><td>${String(v[4]).startsWith("Écartée")?`<span class="tag dash">Écartée</span> ${esc(String(v[4]).replace(/^Écartées? : /,""))}`:esc(v[4])}</td></tr>`).join("")}</tbody></table></div>
      <div><span class="eyebrow">Contenus que je vais créer</span><ul class="why" style="margin-top:6px">${(e.contenus||[]).map(c=>`<li>${esc(c)}</li>`).join("")}</ul></div>
      <div><span class="eyebrow">Mes choix</span><div style="display:flex;flex-direction:column;gap:8px;margin-top:6px">${(e.decisions||[]).map(d=>`<div class="note">${esc(d)}</div>`).join("")}</div></div>
     </div></details>`).join("")}
   </div>
   ${(R.manque||[]).length?`<div class="rsec"><h4>Dans le devis, mais sans variable</h4>${R.manque.map(m=>`<div class="note q"><b>${esc(m[0])}</b><br>${esc(m[1])}</div>`).join("")}</div>`:""}
   ${R.import?`<div class="rsec"><h4>Fichier d'import préparé</h4><p class="lede mono" style="font-size:12.5px">${esc(R.import)}</p></div>`:""}
  </div>`;
}
function constructionVue(p){
  const c=p.construction,t=taches(p),n=t.length,faites=t.filter(x=>x.statut==="fait").length,fini=faites===n;
  const eqs=(c.equipements||[]).map(e=>e.nom===c.equipement_en_cours&&fini?{...e,statut:"fait"}:e);
  return `<div class="rsec"><span class="eyebrow">Intégration en direct${p.demo&&c.simulation?" · exemple animé":""}</span><h3 style="font-size:20px">${esc(c.equipement_en_cours)} ${fini?"intégré":"en cours d'intégration"}</h3>
   <div class="progress"><i style="width:${Math.round(faites/n*100)}%"></i></div></div>
   <ul class="simlist">${t.map(x=>`<li class="${x.statut==="fait"?"done":x.statut==="en_cours"?"now":""}">${x.statut==="fait"?'<span class="ic ok">✓</span>':x.statut==="en_cours"?'<span class="spin sm" role="img" aria-label="en cours"></span>':'<span class="ic wait"></span>'}<span>${esc(x.texte)}${x.statut==="en_cours"?'<span class="dots"></span>':""}</span></li>`).join("")}</ul>
   <div class="rsec"><span class="eyebrow">Équipements du projet</span>
   <div class="eqrow">${eqs.map(e=>`<div class="eq ${e.statut==="fait"?"ok":e.statut==="en_cours"?"now":""}"><b>${esc(e.nom)}</b><span>${e.statut==="fait"?"Terminé":e.statut==="en_cours"?"En cours":"À suivre"}</span></div>`).join("")}</div></div>`;
}
function rapportOnglet(p){
  if(p.construction?.taches&&p.etape>=5&&p.etape<6)return `<div class="report" id="sim" data-sim="${esc(p.id)}">${constructionVue(p)}</div>`;
  if(p.verification)return `<div class="report"><div class="rsec"><span class="eyebrow">Vérification globale</span><h3 style="font-size:20px">Résultat du contrôle</h3>
     <p class="lede">Tout est construit dans la version en développement. Je ne déploie pas : un humain relit ces points, déploie, puis contrôle en Exploitation.</p></div>
     <ul class="vlist">${p.verification.map(v=>`<li><span class="ic ${esc(v.statut)}">${ICON[v.statut]||""}</span><span>${esc(v.texte)}</span><span class="muted mono">${esc(v.detail)}</span></li>`).join("")}</ul></div>`;
  if(p.rapport)return rapportVue(p.rapport);
  return `<div class="report"><div class="rsec"><span class="eyebrow">Rapport</span><h3 style="font-size:20px">${p.etape<=1?"Analyse en cours":"Construction en cours"}</h3>
   <p class="lede">${p.etape<=1?"Le rapport s'affichera ici quand l'analyse sera terminée. Vous recevrez un mail.":"L'agent construit dans la version en développement, selon les deux validations données."}</p></div></div>`;
}
function journal(p){
  const h=state.histo.filter(x=>x.projet===p.id);
  return `<ul class="timeline" style="margin-top:4px">${h.map(x=>`<li class="${x.humain?"human":""}"><time>${esc(courte(x.date))}</time>${x.par?` · <span class="muted">${esc(x.par)}</span>`:""}<p>${esc(x.texte)}</p></li>`).join("")||"<li><p class='muted'>Rien pour l'instant.</p></li>"}</ul>`;
}

const CLIP=`<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true" fill="none"><path d="M10.5 4.5 5.8 9.2a1.5 1.5 0 0 0 2.1 2.1l5-5a3 3 0 0 0-4.2-4.2l-5 5a4.5 4.5 0 0 0 6.4 6.4l4.2-4.2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>`;
const piecesHtml=key=>(state.pieces[key]||[]).map((f,i)=>`<span class="piece">${CLIP}${esc(f.nom)}<button class="retirer" data-retirer="${key}" data-i="${i}" aria-label="Retirer ${esc(f.nom)}">×</button></span>`).join("");
function qItem(p,q,showProject){
  const head=`<div class="qhead"><h4>${esc(q.titre)}</h4><span class="checks">
     ${q.reponse!=null?`<span class="tag dash">Répondu${q.date_reponse?` le ${esc(courte(q.date_reponse))}`:""}</span>`:q.bloquante?`<span class="tag solid">Bloquante</span>`:`<span class="tag">Non bloquante</span>`}
     <span class="tag ${q.portee==="general"?"":"dash"}">${q.portee==="general"?"Tous les sites":"Ce site"}</span></span></div>
   ${showProject?`<a href="#q-${esc(p.id)}" class="muted" style="font-size:12.5px">${esc(p.nom)}</a>`:""}
   <p class="ctx">${esc(q.contexte)}</p>`;
  const liens=(q.pieces||[]).map(f=>/^(\/_blob\/|https:\/\/)/.test(f.url||"")?`<a class="piece" href="${esc(f.url)}" target="_blank" rel="noopener">${CLIP}${esc(f.nom)}</a>`:`<span class="piece">${CLIP}${esc(f.nom)}</span>`).join("");
  if(q.reponse!=null)return `<div class="q done">${head}<div class="ans">${esc(q.reponse)}${q.repondu_par?` <span class="muted">· ${esc(q.repondu_par)}</span>`:""}${liens?`<div class="pieces">${liens}</div>`:""}</div></div>`;
  const key=`${p.id}--${q.cle}`.replace(/[^a-zA-Z0-9_-]/g,"_");
  const input=(q.choix||[]).length
    ?`<div class="choices">${q.choix.map(c=>`<label class="opt"><input type="radio" name="c-${key}" value="${esc(c)}"><span>${esc(c)}</span></label>`).join("")}</div>
      <div class="field"><label for="t-${key}">Précision (facultatif)</label><input type="text" id="t-${key}"></div>`
    :`<div class="field"><label for="t-${key}">Votre réponse</label><textarea id="t-${key}" style="min-height:64px"></textarea></div>`;
  return `<div class="q ${q.bloquante?"block":""}">${head}${input}
    <div class="scope" role="radiogroup" aria-label="Portée de la réponse">
      <label><input type="radio" name="s-${key}" value="site" ${q.portee!=="general"?"checked":""}> Seulement pour ce site</label>
      <label><input type="radio" name="s-${key}" value="general" ${q.portee==="general"?"checked":""}> Pour tous les sites, ne plus la poser</label></div>
    <div class="pieces" id="f-${key}">${piecesHtml(key)}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary sm" data-answer="${esc(p.id)}" data-cle="${esc(q.cle)}" data-key="${key}">Répondre</button>
      <label class="btn sm joindre" ${state.assets||!peutEcrire()?"":"hidden"}>${CLIP}Joindre un document<input type="file" multiple data-joindre="${key}" accept=".pdf,.png,.jpg,.jpeg,.svg,.csv,.txt,.md,.json,image/*,application/pdf" hidden></label></div></div>`;
}
function questionsOnglet(p){
  const open=openQ(p).sort((a,b)=>b.bloquante-a.bloquante);
  const ailleurs=p.questions.filter(q=>q.reponse!=null&&q.origine&&q.origine!==p.nom);
  const ici=p.questions.filter(q=>q.reponse!=null&&!(q.origine&&q.origine!==p.nom));
  return `<div class="qlist">
    ${open.length?open.map(q=>qItem(p,q)).join(""):`<div class="allok">Pas de questions. Tout se passe bien sur ce projet.</div>`}
    ${ailleurs.length?`<div class="rsec" style="margin-top:8px"><span class="eyebrow">Déjà répondu ailleurs, appliqué ici sans reposer la question</span>${ailleurs.map(q=>`<div class="note">${esc(q.titre)} → ${esc(q.reponse)} <span class="muted">(répondu sur ${esc(q.origine)})</span></div>`).join("")}</div>`:""}
    ${ici.length?`<div class="rsec" style="margin-top:8px"><span class="eyebrow">Questions répondues</span>${ici.map(q=>qItem(p,q)).join("")}</div>`:""}
  </div>`;
}

function viewProjet(id,tab){
  const p=P(id);if(!p)return viewProjets();
  const nq=openQ(p).length;
  const t=(k,l,h)=>`<a href="#${h}" aria-current="${tab===k}">${l}</a>`;
  const body=tab==="questions"?questionsOnglet(p):tab==="journal"?journal(p):rapportOnglet(p);
  return `<main class="wrap">
   <a class="back" href="#projets">← Tous les projets</a>
   <div class="phead"><div><span class="eyebrow">${esc(p.client)} · <span class="mono" style="text-transform:none;letter-spacing:0">${esc(p.module)}</span></span><h2>${esc(p.nom)} ${p.pause?`<span class="pausedtag" style="font-size:13px;vertical-align:middle">En pause</span>`:""}${p.demo?` <span class="pausedtag" style="font-size:13px;vertical-align:middle">Exemple</span>`:""}</h2></div>
     <a class="btn sm" href="https://claude.ai/artifact/BXgYKigbX99JbCSCMzv5xU" target="_blank" rel="noopener" style="text-decoration:none">Ouvrir dans l'Atelier Intégration ↗</a></div>
   ${stepper(p)}
   <div class="pgrid">
     <div class="panel"><nav class="ptabs" aria-label="Fiche projet">${t("rapport","Rapport",`p-${p.id}`)}${t("questions",`Questions ${nq?`<span class="badge">${nq}</span>`:""}`,`q-${p.id}`)}${t("journal","Journal",`j-${p.id}`)}</nav>${body}</div>
     <aside class="side">${actionsPanel(p)}${sourcesPanel(p)}</aside>
   </div></main>`;
}

function viewQuestions(){
  const items=[];state.projets.forEach(p=>openQ(p).forEach(q=>items.push([p,q])));
  items.sort((a,b)=>b[1].bloquante-a[1].bloquante);
  return `<main class="wrap"><div style="margin:24px 0 18px"><span class="eyebrow">Toutes les questions</span><h2 style="font-size:26px;margin-top:4px">Questions en attente</h2>
   <p class="muted" style="max-width:72ch">Au moindre doute, l'agent pose une question au lieu de deviner. Une réponse « pour tous les sites » est apprise : la même question ne sera plus posée sur un autre site.</p></div>
   <div class="qlist">${items.length?items.map(([p,q])=>qItem(p,q,true)).join(""):`<div class="allok">Pas de questions en attente.</div>`}</div></main>`;
}
function viewHisto(){
  const f=state.filtre;
  const items=state.histo.filter(h=>f==="tous"||(f==="humain"?h.humain:!h.humain));
  const b=(v,l)=>`<button data-f="${v}" aria-pressed="${f===v}">${l}</button>`;
  return `<main class="wrap"><div style="margin-top:24px"><span class="eyebrow">Traçabilité</span><h2 style="font-size:26px;margin-top:4px">Historique</h2>
   <p class="muted" style="max-width:70ch">Chaque action des agents et chaque décision humaine, avec la date. Un point plein est une décision humaine.</p></div>
   <div class="filters">${b("tous","Tout")}${b("agent","Agents")}${b("humain","Décisions humaines")}</div>
   <ul class="timeline">${items.map(h=>`<li class="${h.humain?"human":""}"><time>${esc(courte(h.date))}</time> · <a href="#p-${esc(h.projet)}" class="muted">${esc(P(h.projet)?.nom||h.projet)}</a>${h.par?` · <span class="muted">${esc(h.par)}</span>`:""}<p>${esc(h.texte)}</p></li>`).join("")||"<li><p class='muted'>Rien pour l'instant.</p></li>"}</ul></main>`;
}
/* Réglages de l'agent de la personne qui regarde : base « reglages/<personne> ».
   L'agent les lit à chaque passage. Si sa tâche planifiée est connue (trigger_id) et que
   le connecteur Claude Code Remote est autorisé, l'horaire est aussi appliqué à la tâche. */
const slug=s=>norm(s).replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")||"moi";
const personne=()=>state.projets.some(p=>p.demo)?"demo":(state.moi.nom||"moi");
const REGLAGES_DEFAUT={actif:true,jours:[1,2,3,4,5],debut:7,fin:19,frequence:1,projets_max:2,prudence:"tres",jusqua:"construction",mails:"",notif:["nouveau","question","rapport","verification"],trigger_id:null};
const mesReglages=()=>({...REGLAGES_DEFAUT,...(state.reglages[slug(personne())]||{})});
const JOURS=[[1,"Lun"],[2,"Mar"],[3,"Mer"],[4,"Jeu"],[5,"Ven"],[6,"Sam"],[0,"Dim"]];
function cronDe(r){
  const jours=r.jours.slice().sort().join(",")||"1-5";
  const heures=r.frequence>=24?`${r.debut}`:`${r.debut}-${r.fin}${r.frequence>1?"/"+r.frequence:""}`;
  return `CRON_TZ=Europe/Paris 7 ${heures} * * ${jours}`;
}
function resumeHoraire(r){
  if(!r.actif)return"Agent arrêté : il ne fait aucun passage";
  const j=JOURS.filter(([n])=>r.jours.includes(n)).map(([,l])=>l).join(", ")||"aucun jour";
  return r.frequence>=24?`un passage par jour à ${r.debut} h · ${j}`:`un passage ${r.frequence===1?"toutes les heures":`toutes les ${r.frequence} h`} de ${r.debut} h à ${r.fin} h · ${j}`;
}
async function scannerMaintenant(btn){
  const r=mesReglages();btn&&(btn.disabled=true);
  try{
    if(r.trigger_id&&state.mcp){
      await state.mcp.callTool("Claude Code Remote","fire_trigger",{trigger_id:r.trigger_id,text:"Passage demandé depuis la page de pilotage (Scanner maintenant)."});
      toast("C'est parti : l'agent fait un passage maintenant.");
    }else if(peutEcrire()&&!state.projets.some(p=>p.demo)){
      await state.db.doc(`commandes/${slug(personne())}`).set({scan_demande:maintenant(),par:state.moi.nom||null});
      toast(r.trigger_id?"Demande enregistrée : autorisez le connecteur Claude Code Remote pour lancer tout de suite.":"Demande enregistrée. Une fois votre agent créé, ce bouton lancera un passage tout de suite.");
    }else toast("Exemple : une fois votre agent créé, ce bouton lance un passage tout de suite.");
  }catch(e){toast(e?.code==="not_granted"?"Connecteur non autorisé : le passage se fera à l'heure prévue.":"Impossible de lancer le passage. Réessayez dans un instant.")}
  btn&&(btn.disabled=false);
}
function panneauAgent(){
  const r=mesReglages();
  const h=(id,v)=>`<select id="${id}">${Array.from({length:24},(_,i)=>`<option value="${i}" ${i===v?"selected":""}>${i} h</option>`).join("")}</select>`;
  const opt=(v,cur,l)=>`<option value="${v}" ${String(v)===String(cur)?"selected":""}>${l}</option>`;
  return `<div class="panel" style="grid-column:1/-1"><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:flex-start">
      <div><h3>Mon agent</h3><p class="muted" style="margin:4px 0 0">Agent de <b>${esc(personne()==="demo"?"vous (exemple)":personne())}</b> · ${esc(resumeHoraire(r))}</p></div>
      <button class="btn primary" id="scanNow">Scanner maintenant</button></div>
    <div class="rgrid">
      <div class="field"><span class="flabel">État</span><label class="switch"><input type="checkbox" id="r-actif" ${r.actif?"checked":""}><span>Agent actif</span></label></div>
      <div class="field"><span class="flabel">Jours de travail</span><div class="jours">${JOURS.map(([n,l])=>`<label><input type="checkbox" class="r-jour" value="${n}" ${r.jours.includes(n)?"checked":""}><span>${l}</span></label>`).join("")}</div></div>
      <div class="field"><label for="r-debut" class="flabel">Début</label>${h("r-debut",r.debut)}</div>
      <div class="field"><label for="r-fin" class="flabel">Fin</label>${h("r-fin",r.fin)}</div>
      <div class="field"><label for="r-freq" class="flabel">Fréquence des passages</label><select id="r-freq">${opt(1,r.frequence,"Toutes les heures")}${opt(2,r.frequence,"Toutes les 2 heures")}${opt(4,r.frequence,"Toutes les 4 heures")}${opt(24,r.frequence,"Une fois par jour (heure de début)")}</select></div>
      <div class="field"><label for="r-max" class="flabel">Projets traités en même temps</label><select id="r-max">${[1,2,3,4,5].map(n=>opt(n,r.projets_max,`${n} projet${n>1?"s":""}`)).join("")}</select><small class="muted">Les autres attendent leur tour. La pause d'une carte reste prioritaire.</small></div>
      <div class="field"><label for="r-jusqua" class="flabel">Jusqu'où l'agent va seul</label><select id="r-jusqua">${opt("rapport",r.jusqua,"Jusqu'au rapport (lecture seule, pour tester)")}${opt("import",r.jusqua,"Jusqu'à l'import des variables")}${opt("construction",r.jusqua,"Jusqu'à la construction dans le Designer")}</select><small class="muted">Les validations et le déploiement restent toujours humains.</small></div>
      <div class="field"><label for="r-prudence" class="flabel">Questions</label><select id="r-prudence">${opt("tres",r.prudence,"Au moindre doute (recommandé)")}${opt("normal",r.prudence,"Seulement si une information manque")}</select></div>
      <div class="field"><label for="r-mail" class="flabel">Mail de notification</label><input type="email" id="r-mail" value="${esc(r.mails)}" placeholder="prenom.nom@scorp-io.com"></div>
      <div class="field"><span class="flabel">Me prévenir quand</span><div class="jours">${[["nouveau","Nouveau module"],["question","Question"],["rapport","Rapport prêt"],["verification","Vérification finie"]].map(([v,l])=>`<label><input type="checkbox" class="r-notif" value="${v}" ${r.notif.includes(v)?"checked":""}><span>${l}</span></label>`).join("")}</div></div>
    </div>
    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><button class="btn primary" id="r-save">Enregistrer les réglages</button>
      <span class="muted" style="font-size:12.5px">${r.trigger_id?"L'horaire est appliqué à votre tâche planifiée.":"Votre tâche planifiée n'est pas encore créée : les réglages seront appliqués à sa création."}</span></div>
  </div>`;
}
async function enregistrerReglages(){
  const v=id=>document.getElementById(id);
  const r={...mesReglages(),actif:v("r-actif").checked,jours:[...document.querySelectorAll(".r-jour:checked")].map(x=>+x.value),
    debut:+v("r-debut").value,fin:+v("r-fin").value,frequence:+v("r-freq").value,projets_max:+v("r-max").value,
    jusqua:v("r-jusqua").value,prudence:v("r-prudence").value,mails:v("r-mail").value.trim(),notif:[...document.querySelectorAll(".r-notif:checked")].map(x=>x.value)};
  if(r.fin<=r.debut&&r.frequence<24){toast("L'heure de fin doit être après l'heure de début");return}
  if(!r.jours.length){toast("Choisissez au moins un jour");return}
  r.cron=cronDe(r);r.maj=maintenant();r.personne=personne();
  state.reglages[slug(personne())]=r;
  if(peutEcrire()){
    try{await state.db.doc(`reglages/${slug(personne())}`).set(r)}catch(e){toast("Enregistrement impossible. Réessayez dans un instant.");return}
    if(r.trigger_id&&state.mcp){try{await state.mcp.callTool("Claude Code Remote","update_trigger",{trigger_id:r.trigger_id,cron_expression:r.cron,enabled:r.actif});toast("Réglages enregistrés et appliqués à votre agent.");route();return}catch(e){toast("Réglages enregistrés. L'horaire sera appliqué au prochain passage.");route();return}}
  }
  toast("Réglages enregistrés.");route();
}

function viewReglages(){
  const c=(n,s,d)=>`<div class="conn"><div><b>${n}</b><br><small class="muted">${d}</small></div><span class="tag ${s==="ok"?"solid":"dash"}">${s==="ok"?"Connecté":"À connecter"}</span></div>`;
  return `<main class="wrap"><div style="margin-top:24px"><span class="eyebrow">Configuration</span><h2 style="font-size:26px;margin-top:4px">Réglages</h2>
   <p class="muted" style="max-width:70ch">Chaque personne règle son propre agent : quand il travaille, combien de projets à la fois, jusqu'où il va seul. Les clés des connecteurs restent dans les secrets de l'environnement Claude Code, jamais dans cette page.</p></div>
   <div class="sgrid">${panneauAgent()}${panneauVersions()}
    <div class="panel"><h3>Connexions</h3>
      ${c("Page de pilotage",state.source==="base"?"ok":"no","Base partagée : projets, questions, validations, historique")}
      ${c("Bastion","no","Liste des modules, connexions, acquisition, export et import des variables")}
      ${c("Odoo","no","Application Projet : projets CSM, devis, responsable du projet")}
      ${c("Google Drive","no","Dossiers clients : devis, photos, listes d'équipements, plans")}
      ${c("Site d'attribution","no","Projets attribués à chaque personne")}
      ${c("Designer SCorp-io","no","Modèles d'objets, contenus, synoptiques. Accès par clé API à définir")}
    </div>
    <div class="panel"><h3>Détection</h3><ul class="why">
      <li>Chaque personne a son agent : une tâche planifiée sur son compte Claude, réglée ci-dessus.</li>
      <li>Détection : +1 module sur le bastion depuis le dernier scan.</li>
      <li>Lien entre les sources : même nom pour le module, le projet Odoo, le dossier Drive et le projet Designer.</li></ul></div>
    <div class="panel"><h3>Règles de l'agent</h3>
      <ul class="why">
       <li>Au moindre doute, il pose une question. Il ne fait rien au hasard.</li>
       <li>Une question déjà répondue « pour tous les sites » n'est plus posée.</li>
       <li>Il ne travaille pas sur un projet en pause.</li>
       <li>Il ne crée pas de projet dans le Designer : il attend que l'équipe le crée.</li>
       <li>Il ne commence l'intégration qu'après la validation du responsable du projet.</li>
       <li>Il ne déploie jamais : un humain déploie après la vérification.</li>
       <li>Il applique la Bibliothèque des synoptiques et les skills SCorp-io.</li>
      </ul></div>
   </div></main>`;
}

/* ------------------------------------------------------ routage, actions */
function route(){
  const h=(location.hash||"#projets").slice(1);
  let view="projets",html;const m=h.match(/^([pqj])-(.+)$/);
  if(m)html=viewProjet(m[2],{p:"rapport",q:"questions",j:"journal"}[m[1]]);
  else if(h==="questions"){view="questions";html=viewQuestions()}
  else if(h==="historique"){view="historique";html=viewHisto()}
  else if(h==="reglages"){view="reglages";html=viewReglages()}
  else if(h==="outils"){view="outils";html=viewOutils()}
  else if(h==="consommation"){view="consommation";html=viewConso()}
  else html=viewProjets();
  document.getElementById("app").innerHTML=header(view)+html;
  bind(m?m[2]:null);
}
async function basculerPause(p){
  const pause=!p.pause;
  if(await ecrireProjet(p,{pause},pause?"Projet mis en pause.":"Projet repris."))toast(pause?`${p.nom} : en pause`:`${p.nom} : repris`);
}
function bind(pid){
  const $=s=>document.querySelector(s);
  document.querySelectorAll("[data-vue]").forEach(b=>b.addEventListener("click",()=>{state.vue=b.dataset.vue;route()}));
  document.querySelectorAll(".filters button[data-f]").forEach(b=>b.addEventListener("click",()=>{state.filtre=b.dataset.f;route()}));
  document.querySelectorAll("[data-pause]").forEach(b=>b.addEventListener("click",e=>{e.preventDefault();basculerPause(P(b.dataset.pause))}));
  document.querySelectorAll("[data-answer]").forEach(b=>b.addEventListener("click",async()=>{
    const p=P(b.dataset.answer),cle=b.dataset.cle,key=b.dataset.key;
    const c=document.querySelector(`input[name="c-${key}"]:checked`)?.value,t=document.getElementById(`t-${key}`)?.value.trim();
    const pieces=state.pieces[key]||[];
    if(!c&&!t&&!pieces.length){toast("Choisissez une option, écrivez une réponse ou joignez un document");return}
    const portee=document.querySelector(`input[name="s-${key}"]:checked`)?.value||"site";
    const reponse=[c,t].filter(Boolean).join(". ")||`Document${pieces.length>1?"s":""} joint${pieces.length>1?"s":""}`,date=maintenant();
    const questions=p.questions.map(q=>q.cle===cle?{...q,reponse,portee,date_reponse:date,repondu_par:state.moi.nom||null,pieces}:q);
    const q=questions.find(x=>x.cle===cle);
    b.disabled=true;
    const ok=await ecrireProjet(p,{questions},`Réponse${portee==="general"?" pour tous les sites":""} : « ${q.titre} » → ${reponse}`);
    if(ok&&portee==="general"&&peutEcrire()){
      try{await state.db.doc(`reponses/${cle.replace(/[^a-zA-Z0-9_-]/g,"_").slice(0,120)}`).set({cle,titre:q.titre,reponse,origine:p.nom,repondu_par:state.moi.nom||null,date})}catch(e){}
    }
    if(ok){delete state.pieces[key];toast(portee==="general"?"Réponse apprise : elle ne sera plus posée":"Réponse envoyée à l'agent")}else b.disabled=false;
  }));
  document.querySelectorAll("[data-joindre]").forEach(inp=>inp.addEventListener("change",async()=>{
    const key=inp.dataset.joindre,files=[...inp.files];inp.value="";if(!files.length)return;
    const liste=state.pieces[key]=state.pieces[key]||[];
    for(const f of files){
      if(!state.assets){liste.push({nom:f.name,url:"",id:null});continue}
      try{toast(`Envoi de ${f.name}…`);const r=await state.assets.upload(f);liste.push({nom:f.name,url:r.url,id:r.id,type:r.contentType});toast(`${f.name} joint`)}
      catch(e){toast(e?.code==="too_large"?`${f.name} est trop lourd (20 Mo au plus).`:e?.code==="unsupported_type"?`Type de fichier non accepté : ${f.name}`:`Envoi impossible : ${f.name}`)}
    }
    const zone=document.getElementById(`f-${key}`);if(zone){zone.innerHTML=piecesHtml(key);lierRetirer()}
  }));
  lierRetirer();
  document.querySelectorAll("#scanNow").forEach(b=>b.addEventListener("click",()=>scannerMaintenant(b)));
  $("#r-save")?.addEventListener("click",enregistrerReglages);
  lierSuivi();
  if(!pid)return;const p=P(pid);if(!p)return;
  $("#pauseOne")?.addEventListener("click",()=>basculerPause(p));
  $("#valider")?.addEventListener("click",async e=>{
    const v=VALIDATIONS[p.etape];if(!v)return;e.target.disabled=true;
    if(await ecrireProjet(p,{etape:v.suivante,activite:""},`${v.nom} donnée.`))toast(`${v.nom} donnée. L'agent reprend au prochain passage.`);else e.target.disabled=false;
  });
  $("#modifier")?.addEventListener("click",()=>{state.editing=true;route();document.getElementById("modif")?.focus()});
  $("#cancelModif")?.addEventListener("click",()=>{state.editing=false;route()});
  $("#sendModif")?.addEventListener("click",async()=>{const v=document.getElementById("modif").value.trim();if(!v){toast("Écrivez ce qu'il faut changer");return}
    const demandes=[...(p.demandes||[]),{texte:v,date:maintenant(),par:state.moi.nom||null,traitee:false}];
    if(await ecrireProjet(p,{demandes},`Demande de modification : « ${v} »`)){state.editing=false;toast("Envoyé. L'agent met à jour le rapport au prochain passage.");route()}});
}
function lierRetirer(){document.querySelectorAll("[data-retirer]").forEach(b=>b.onclick=()=>{const k=b.dataset.retirer,l=state.pieces[k]||[];l.splice(+b.dataset.i,1);const z=document.getElementById(`f-${k}`);if(z){z.innerHTML=piecesHtml(k);lierRetirer()}})}
addEventListener("hashchange",()=>{state.editing=false;route();scrollTo(0,0)});

/* Animation des exemples et rafraîchissement de la ligne d'activité, sans tout redessiner. */
setInterval(()=>{
  if(!state.projets.some(p=>p.demo&&p.construction?.simulation))return;
  simTick++;
  const sp=document.getElementById("sim");if(sp)sp.innerHTML=constructionVue(P(sp.dataset.sim));
  document.querySelectorAll("[data-act]").forEach(el=>{const p=P(el.dataset.act);if(!p)return;const e=etat(p);if(e.type==="work")el.firstElementChild.textContent=e.txt});
},2000);

/* ------------------------------------------------------------ démarrage */
function apercu(){state.source="apercu";appliquer(charger(EXEMPLE));state.moi.nom="demo";route()}
async function demarrer(){
  route();
  const secours=setTimeout(()=>{if(state.source==="chargement")apercu()},10000);
  const [db,user]=await Promise.all([window.claude?.use?.("db")??null,window.claude?.use?.("user")??null]).catch(()=>[null,null]);
  if(!db){clearTimeout(secours);apercu();return}
  state.db=db;state.user=user;
  if(user){try{const me=await user.me();state.moi={id:me.id,nom:me.name||""}}catch(e){}}
  window.claude.use("assets").then(a=>{state.assets=a;if(a&&state.source==="base")route()}).catch(()=>{});
  window.claude.use("mcp").then(m=>{state.mcp=m}).catch(()=>{});
  const reafficher=()=>{if(state.source!=="base")return;const a=document.activeElement;if(a&&/^(TEXTAREA|INPUT|SELECT)$/.test(a.tagName))return;route()};
  db.collection("consommation").orderBy("tri","desc").limit(500).onSnapshot(s=>{state.conso=s.docs.map(d=>({id:d.id,...d.data()}));reafficher()},()=>{});
  db.collection("outils").onSnapshot(s=>{state.outils=s.docs.map(d=>({id:d.id,...d.data()}));reafficher()},()=>{});
  db.collection("reglages").onSnapshot(s=>{state.reglages=Object.fromEntries(s.docs.map(d=>[d.id,d.data()]));
    if(location.hash!=="#reglages"&&state.source==="base")route()},()=>{});
  const par={projets:[],historique:[],reponses:[],meta:[]};
  const arrive=new Set(),noms=["projets","historique","reponses","meta"];
  const maj=()=>{if(arrive.size<noms.length)return;clearTimeout(secours);state.source="base";appliquer(par);
    const actif=document.activeElement;if(actif&&/^(TEXTAREA|INPUT)$/.test(actif.tagName)&&actif.value)return;route()};
  const erreur=()=>{clearTimeout(secours);if(state.source==="chargement")apercu()};
  noms.forEach(n=>{
    const q=n==="historique"?db.collection(n).orderBy("tri","desc").limit(200):db.collection(n);
    q.onSnapshot(s=>{par[n]=s.docs.map(d=>({id:d.id,...d.data()}));arrive.add(n);maj()},erreur);
  });
}
demarrer();
