/* Suivi : outils de Dydy, jetons consommés, versions.
   Ajouté au script de la page par web/construire.py, après app.js.
   VERSION, NOUVEAUTES et OUTILS_BASE sont écrits par construire.py depuis le dépôt. */

const nf=new Intl.NumberFormat("fr-FR");
const jetonsCourt=n=>n>=1e9?`${(n/1e9).toLocaleString("fr-FR",{maximumFractionDigits:1})} Md`:n>=1e6?`${(n/1e6).toLocaleString("fr-FR",{maximumFractionDigits:1})} M`:n>=1e3?`${(n/1e3).toLocaleString("fr-FR",{maximumFractionDigits:1})} k`:nf.format(n||0);
const euros=v=>v==null?"—":v.toLocaleString("fr-FR",{style:"currency",currency:"EUR",maximumFractionDigits:v<10?2:0});
const TYPES_JETONS=[["entree","Entrée"],["sortie","Sortie"],["cache_ecriture","Écriture du cache"],["cache_lecture","Lecture du cache"]];
const PRIX_CLES=TYPES_JETONS.map(([k])=>k);

/* ------------------------------------------------------------ Consommation */
function prixRenseignes(){const p=state.couts||{};return PRIX_CLES.every(k=>p[k]!==undefined&&p[k]!==""&&!isNaN(+p[k]))}
function coutDe(j){if(!prixRenseignes())return null;return PRIX_CLES.reduce((s,k)=>s+(j?.[k]||0)*(+state.couts[k])/1e6,0)}
function sommeJetons(liste){const t={entree:0,sortie:0,cache_ecriture:0,cache_lecture:0,total:0};liste.forEach(c=>{PRIX_CLES.forEach(k=>t[k]+=c.jetons?.[k]||0);t.total+=c.jetons?.total||0});return t}
function jetonsDuProjet(pid){
  // Un passage qui a travaillé sur plusieurs projets est réparti à parts égales entre eux.
  let total=0,passages=0;
  state.conso.forEach(c=>{const ps=c.projets||[];if(ps.includes(pid)){total+=(c.jetons?.total||0)/ps.length;passages++}});
  return{total:Math.round(total),passages};
}
function graphiqueJours(liste){
  const jours=[];const auj=new Date();
  for(let i=29;i>=0;i--){const d=new Date(auj);d.setDate(d.getDate()-i);jours.push(d.toISOString().slice(0,10))}
  const parJour=Object.fromEntries(jours.map(j=>[j,0]));
  liste.forEach(c=>{if(c.jour in parJour)parJour[c.jour]+=c.jetons?.total||0});
  const max=Math.max(1,...Object.values(parJour));
  const W=1200,H=220,g=48,bw=(W-g-8)/30;
  const barres=jours.map((j,i)=>{const h=Math.round((parJour[j]/max)*(H-40));return `<rect x="${(g+i*bw+2).toFixed(1)}" y="${H-20-h}" width="${(bw-4).toFixed(1)}" height="${h}" rx="3" fill="var(--gtb-texte)" fill-opacity="${parJour[j]?0.85:0}"><title>${j.slice(8)}/${j.slice(5,7)} : ${nf.format(parJour[j])} jetons</title></rect>`}).join("");
  const reperes=[0,0.5,1].map(f=>`<line x1="${g}" x2="${W}" y1="${H-20-f*(H-40)}" y2="${H-20-f*(H-40)}" stroke="var(--t-12)"/><text x="${g-6}" y="${H-16-f*(H-40)}" text-anchor="end" font-size="11" fill="var(--t-60)">${jetonsCourt(max*f)}</text>`).join("");
  const dates=[0,10,20,29].map(i=>`<text x="${(g+i*bw+bw/2).toFixed(1)}" y="${H-4}" text-anchor="middle" font-size="11" fill="var(--t-60)">${jours[i].slice(8)}/${jours[i].slice(5,7)}</text>`).join("");
  return `<div class="tablewrap" style="border:0"><svg viewBox="0 0 ${W} ${H}" style="width:100%;min-width:520px;height:auto" role="img" aria-label="Jetons consommés par jour sur 30 jours">${reperes}${barres}${dates}</svg></div>`;
}
function viewConso(){
  const mois=new Date().toISOString().slice(0,7);
  const ceMois=state.conso.filter(c=>(c.jour||"").startsWith(mois));
  const t=sommeJetons(ceMois),cout=coutDe(t);
  const parPersonne={};ceMois.forEach(c=>{const k=c.personne||"—";(parPersonne[k]=parPersonne[k]||[]).push(c)});
  const projetsVus=new Set();ceMois.forEach(c=>(c.projets||[]).forEach(p=>projetsVus.add(p)));
  const lignesProjets=[...projetsVus].map(pid=>{let tot=0,n=0;ceMois.forEach(c=>{const ps=c.projets||[];if(ps.includes(pid)){tot+=(c.jetons?.total||0)/ps.length;n++}});return[pid,Math.round(tot),n]}).sort((a,b)=>b[1]-a[1]);
  const vide=!state.conso.length;
  const champ=(k,l)=>`<div class="field"><label for="prix-${k}">${l} (€ par million)</label><input type="text" inputmode="decimal" id="prix-${k}" value="${esc(state.couts?.[k]??"")}" placeholder="à renseigner"></div>`;
  return `<main class="wrap"><div style="margin:24px 0 18px"><span class="eyebrow">Suivi des coûts</span><h2 style="font-size:26px;margin-top:4px">Consommation</h2>
   <p class="muted" style="max-width:76ch">À la fin de chaque passage, Dydy mesure les jetons réellement consommés (dans le journal de sa session Claude Code) et les enregistre ici. Le coût en euros n'est qu'une estimation, calculée avec les prix renseignés plus bas : sur un abonnement, le coût réel est l'abonnement, et ces jetons comptent dans le quota.</p></div>
   ${vide?`<div class="allok">Aucun passage mesuré pour l'instant. Dès qu'un agent tournera, chaque passage apparaîtra ici avec ses jetons, sa durée et sa version.</div>`:`
   <div class="scans" style="margin-top:0">
    <div class="scan"><span class="eyebrow">Ce mois-ci</span><b>${jetonsCourt(t.total)}</b><span class="muted">jetons</span></div>
    <div class="scan"><span class="eyebrow">Passages</span><b>${ceMois.length}</b><span class="muted">${ceMois.length?`${jetonsCourt(Math.round(t.total/ceMois.length))} par passage en moyenne`:"ce mois-ci"}</span></div>
    <div class="scan"><span class="eyebrow">Lecture du cache</span><b>${t.total?Math.round(t.cache_lecture/t.total*100):0} %</b><span class="muted">des jetons, la part la moins chère</span></div>
    <div class="scan"><span class="eyebrow">Coût estimé</span><b>${euros(cout)}</b><span class="muted">${cout==null?"prix à renseigner plus bas":"ce mois-ci, estimation"}</span></div>
   </div>
   <div class="panel" style="margin-top:16px"><h3>Jetons par jour, 30 derniers jours</h3>${graphiqueJours(state.conso)}</div>
   <div class="sgrid">
    <div class="panel"><h3>Par personne, ce mois-ci</h3><div class="tablewrap"><table style="min-width:0"><thead><tr><th>Personne</th><th>Passages</th><th>Jetons</th><th>Coût estimé</th></tr></thead><tbody>${Object.entries(parPersonne).map(([p,l])=>{const s=sommeJetons(l);return `<tr><td>${esc(nomAffiche(p))}</td><td>${l.length}</td><td>${jetonsCourt(s.total)}</td><td>${euros(coutDe(s))}</td></tr>`}).join("")||"<tr><td colspan='4' class='muted'>Rien ce mois-ci</td></tr>"}</tbody></table></div></div>
    <div class="panel"><h3>Par projet, ce mois-ci</h3><div class="tablewrap"><table style="min-width:0"><thead><tr><th>Projet</th><th>Passages</th><th>Jetons</th></tr></thead><tbody>${lignesProjets.map(([pid,tot,n])=>`<tr><td>${esc(P(pid)?.nom||pid)}</td><td>${n}</td><td>${jetonsCourt(tot)}</td></tr>`).join("")||"<tr><td colspan='3' class='muted'>Rien ce mois-ci</td></tr>"}</tbody></table></div><p class="muted" style="font-size:12.5px;margin:0">Un passage qui a travaillé sur plusieurs projets est réparti à parts égales.</p></div>
    <div class="panel"><h3>Par type de jeton, ce mois-ci</h3><div class="tablewrap"><table style="min-width:0"><thead><tr><th>Type</th><th>Jetons</th><th>Part</th></tr></thead><tbody>${TYPES_JETONS.map(([k,l])=>`<tr><td>${l}</td><td>${jetonsCourt(t[k])}</td><td>${t.total?Math.round(t[k]/t.total*100):0} %</td></tr>`).join("")}</tbody></table></div></div>
   </div>
   <div class="panel" style="margin-top:16px"><h3>Derniers passages</h3><div class="tablewrap"><table><thead><tr><th>Date</th><th>Personne</th><th>Projets</th><th>Jetons</th><th>Durée</th><th>Version</th></tr></thead><tbody>${state.conso.slice(0,25).map(c=>`<tr><td>${esc(courte(c.date))}</td><td>${esc(nomAffiche(c.personne))}</td><td>${(c.projets||[]).map(p=>esc(P(p)?.nom||p)).join(", ")||"—"}</td><td>${jetonsCourt(c.jetons?.total||0)}</td><td>${c.duree_s!=null?`${Math.round(c.duree_s/60)} min`:"—"}</td><td class="mono">${esc(c.version||"—")}</td></tr>`).join("")}</tbody></table></div></div>`}
   <div class="panel" style="margin-top:16px"><h3>Prix pour l'estimation</h3>
    <p class="muted" style="margin:0;font-size:13px">En euros par million de jetons, selon le modèle et l'offre de l'entreprise. Laissez vide si vous ne voulez que les jetons.</p>
    <div class="rgrid">${TYPES_JETONS.map(([k,l])=>champ(k,l)).join("")}</div>
    <div><button class="btn primary sm" id="prix-save">Enregistrer les prix</button></div></div>
  </main>`;
}
async function enregistrerPrix(){
  const p={};for(const k of PRIX_CLES){const v=document.getElementById(`prix-${k}`).value.trim().replace(",",".");if(v&&isNaN(+v)){toast("Un prix doit être un nombre, par exemple 3 ou 0,30");return}p[k]=v===""?"":+v}
  p.maj=maintenant();p.par=state.moi.nom||null;state.couts=p;
  if(peutEcrire()){try{await state.db.doc("meta/couts").set(p)}catch(e){toast("Enregistrement impossible. Réessayez dans un instant.");return}}
  toast("Prix enregistrés.");route();
}

/* ------------------------------------------------------------------- Outils */
const TYPES_OUTILS=[["skill","Skills"],["artefact","Artefacts"],["connecteur","Connecteurs"],["document","Documents"]];
const STATUTS={disponible:"Disponible",a_verifier:"À vérifier",a_brancher:"À brancher",a_ajouter:"À ajouter",ajoute:"Ajouté"};
function outils(){
  const parId=new Map(OUTILS_BASE.map(o=>[o.id,{...o,base:true}]));
  state.outils.forEach(o=>parId.set(o.id,{...(parId.get(o.id)||{}),...o}));
  return [...parId.values()];
}
function viewOutils(){
  const f=state.filtreOutils||"tous";
  const liste=outils().filter(o=>f==="tous"||o.type===f);
  const b=(v,l)=>`<button data-fo="${v}" aria-pressed="${f===v}">${l}</button>`;
  const etapes=o=>(o.etapes||[]).map(e=>STEPS[e-1]?.[0]).filter(Boolean).join(" · ");
  const carte=o=>{
    const lien=/^https:\/\//.test(o.lien||"")?`<a href="${esc(o.lien)}" target="_blank" rel="noopener">Ouvrir ↗</a>`:"";
    const piece=o.piece?.url&&/^(\/_blob\/|https:\/\/)/.test(o.piece.url)?`<a class="piece" href="${esc(o.piece.url)}" target="_blank" rel="noopener">${CLIP}${esc(o.piece.nom)}</a>`:"";
    const actif=o.actif!==false;
    return `<div class="panel outil ${actif?"":"inactif"}" style="gap:10px">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start"><h3 style="font-size:15.5px;overflow-wrap:anywhere">${esc(o.nom)}</h3><span class="tag ${o.statut==="disponible"||o.statut==="ajoute"?"solid":"dash"}">${STATUTS[o.statut]||esc(o.statut||"")}</span></div>
      <p class="muted" style="margin:0;font-size:13.5px">${esc(o.description||"")}</p>
      ${etapes(o)?`<p style="margin:0;font-size:12.5px" class="faint">Étapes : ${esc(etapes(o))}</p>`:""}
      ${o.ajoute_par?`<p style="margin:0;font-size:12.5px" class="faint">Ajouté par ${esc(o.ajoute_par)}${o.date?` le ${esc(courte(o.date))}`:""}</p>`:""}
      <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:auto">${lien}${piece}
        <label class="switch" style="padding:0;font-size:13px"><input type="checkbox" data-actif="${esc(o.id)}" ${actif?"checked":""}> Utilisé par Dydy</label>
        ${o.base?"":`<button class="btn sm" data-retirer-outil="${esc(o.id)}">Retirer</button>`}</div>
    </div>`;
  };
  const opts=TYPES_OUTILS.map(([v,l])=>`<option value="${v}">${l.slice(0,-1)}</option>`).join("");
  return `<main class="wrap"><div style="margin:24px 0 18px"><span class="eyebrow">Ce que Dydy sait utiliser</span><h2 style="font-size:26px;margin-top:4px">Outils</h2>
   <p class="muted" style="max-width:76ch">Les skills, artefacts, connecteurs et documents que Dydy utilise à chaque étape. Ajoutez-en un : Dydy le lira dès son prochain passage. Décochez « Utilisé par Dydy » pour qu'il l'ignore.</p></div>
   <div class="filters" style="margin:0 0 14px">${b("tous","Tout")}${TYPES_OUTILS.map(([v,l])=>b(v,l)).join("")}</div>
   <div class="sgrid outils-grille" style="margin-top:0">${liste.map(carte).join("")||`<div class="allok">Aucun outil de ce type.</div>`}</div>
   <div class="panel" style="margin-top:20px"><h3>Ajouter un outil</h3>
    <div class="rgrid">
     <div class="field"><label for="o-type">Type</label><select id="o-type">${opts}</select></div>
     <div class="field"><label for="o-nom">Nom</label><input type="text" id="o-nom" placeholder="ex. Règles du rapport GTB"></div>
     <div class="field"><label for="o-lien">Lien (facultatif)</label><input type="text" id="o-lien" placeholder="https://claude.ai/artifact/…"></div>
    </div>
    <div class="field"><label for="o-desc">À quoi il sert, et quand Dydy doit l'utiliser</label><textarea id="o-desc" style="min-height:70px"></textarea></div>
    <div class="field"><span class="flabel">Étapes concernées</span><div class="jours">${STEPS.map((s,i)=>`<label><input type="checkbox" class="o-etape" value="${i+1}"><span>${i+1} · ${s[0]}</span></label>`).join("")}</div></div>
    <div class="pieces" id="o-piece">${state.pieceOutil?`<span class="piece">${CLIP}${esc(state.pieceOutil.nom)}</span>`:""}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary sm" id="o-ajouter">Ajouter l'outil</button>
     <label class="btn sm joindre" ${state.assets||!peutEcrire()?"":"hidden"}>${CLIP}Joindre un fichier (SKILL.md, PDF…)<input type="file" id="o-fichier" accept=".md,.txt,.pdf,.json,.csv,image/*,application/pdf" hidden></label></div>
    <p class="muted" style="margin:0;font-size:12.5px">Un skill se partage d'abord dans l'organisation Claude. Ici, joignez son fichier SKILL.md : Dydy le lit et le suit même s'il n'est pas encore installé.</p>
   </div>
  </main>`;
}
async function ajouterOutil(){
  const v=id=>document.getElementById(id)?.value.trim()||"";
  const nom=v("o-nom"),lien=v("o-lien"),description=v("o-desc"),type=v("o-type");
  if(!nom){toast("Donnez un nom à l'outil");return}
  if(lien&&!/^https:\/\//.test(lien)){toast("Le lien doit commencer par https://");return}
  const id=slug(`${type}-${nom}`).slice(0,80);
  const o={id,type,nom,lien,description,etapes:[...document.querySelectorAll(".o-etape:checked")].map(x=>+x.value),statut:"ajoute",actif:true,ajoute_par:state.moi.nom||null,date:maintenant(),piece:state.pieceOutil||null};
  if(peutEcrire()){try{await state.db.doc(`outils/${id}`).set(o)}catch(e){toast("Enregistrement impossible. Réessayez dans un instant.");return}}
  else state.outils.push(o);
  state.pieceOutil=null;toast(`${nom} ajouté. Dydy l'utilisera au prochain passage.`);route();
}
async function basculerOutil(id,actif){
  const o=outils().find(x=>x.id===id);if(!o)return;
  if(peutEcrire()){try{await state.db.doc(`outils/${id}`).set({...o,base:undefined,actif})}catch(e){toast("Enregistrement impossible.");return}}
  else{const i=state.outils.findIndex(x=>x.id===id);i>=0?state.outils[i].actif=actif:state.outils.push({id,actif})}
  toast(actif?`${o.nom} : utilisé par Dydy`:`${o.nom} : ignoré par Dydy`);
}
async function retirerOutil(id){
  if(peutEcrire()){try{await state.db.doc(`outils/${id}`).delete()}catch(e){toast("Suppression impossible.");return}}
  else state.outils=state.outils.filter(x=>x.id!==id);
  toast("Outil retiré.");route();
}

/* ------------------------------------------------------------------ Versions */
function panneauVersions(){
  const agentVu=state.meta?.version;
  return `<div class="panel" style="grid-column:1/-1"><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:baseline"><h3>Versions</h3>
    <span class="muted" style="font-size:13px">Page : <span class="mono">v${esc(VERSION)}</span>${agentVu?` · dernier passage d'un agent : <span class="mono">v${esc(agentVu)}</span>`:""}</span></div>
    ${agentVu&&agentVu!==VERSION?`<p class="note q" style="margin:0">La page et l'agent n'ont pas la même version : le prochain passage reprendra le code à jour depuis GitHub.</p>`:""}
    <div class="lignes-versions">${NOUVEAUTES.map(v=>`<div class="version"><div><b class="mono">v${esc(v.version)}</b><br><span class="faint" style="font-size:12.5px">${esc(v.date)}</span></div><ul class="why">${v.lignes.map(l=>`<li>${esc(l)}</li>`).join("")}</ul></div>`).join("")}</div>
  </div>`;
}

/* ------------------------------------------------------- liaison des actions */
function lierSuivi(){
  document.getElementById("prix-save")?.addEventListener("click",enregistrerPrix);
  document.querySelectorAll("[data-fo]").forEach(b=>b.addEventListener("click",()=>{state.filtreOutils=b.dataset.fo;route()}));
  document.querySelectorAll("[data-actif]").forEach(c=>c.addEventListener("change",()=>basculerOutil(c.dataset.actif,c.checked)));
  document.querySelectorAll("[data-retirer-outil]").forEach(b=>b.addEventListener("click",()=>retirerOutil(b.dataset.retirerOutil)));
  document.getElementById("o-ajouter")?.addEventListener("click",ajouterOutil);
  document.getElementById("o-fichier")?.addEventListener("change",async e=>{
    const f=e.target.files[0];e.target.value="";if(!f)return;
    if(!state.assets){state.pieceOutil={nom:f.name,url:"",id:null}}
    else{try{toast(`Envoi de ${f.name}…`);const r=await state.assets.upload(f);state.pieceOutil={nom:f.name,url:r.url,id:r.id,type:r.contentType};toast(`${f.name} joint`)}catch(err){toast(err?.code==="unsupported_type"?"Type de fichier non accepté : joignez un .md, .txt ou .pdf":"Envoi impossible.");return}}
    const z=document.getElementById("o-piece");if(z)z.innerHTML=`<span class="piece">${CLIP}${esc(state.pieceOutil.nom)}</span>`;
  });
}
