(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const view = $("#view");
  let model = null;
  let state = {last_read:null,favorites:[],bookmarks:[]};
  let toastTimer = 0;
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const api = async (path, options={}) => {
    const response = await fetch(path,{cache:"no-store",...options,headers:{Accept:"application/json",...(options.headers||{})}});
    const type=response.headers.get("content-type")||"";
    const body=type.includes("application/json")?await response.json():null;
    if(!response.ok)throw new Error(body?.error||"Local request failed.");
    return body;
  };
  const routeInfo=()=>{
    const raw=location.hash.slice(1)||"home", split=raw.indexOf("?");
    const path=split<0?raw:raw.slice(0,split);
    return {name:path.split("/")[0]||"home",arg:path.split("/").slice(1).map(decodeURIComponent).join("/"),
            params:new URLSearchParams(split<0?"":raw.slice(split+1))};
  };
  const go=value=>{location.hash=value.startsWith("#")?value.slice(1):value;};
  const docLink=(id,page=1)=>"#read/"+encodeURIComponent(id)+"?page="+page;
  const categoryLink=category=>"#category/"+encodeURIComponent(category);
  const byId=id=>model.documents.find(doc=>doc.document_id===id);
  const fact=(label,value)=>'<div class="fact-row"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>';
  const heading=(eyebrow,title,lead)=>'<div class="page-heading"><div><p class="eyebrow">'+esc(eyebrow)+'</p><h1>'+esc(title)+'</h1><p class="lead">'+esc(lead)+'</p></div></div>';

  function documentRow(doc){
    return '<article class="document-row"><div class="document-row-main"><p class="eyebrow">'+esc(doc.category)+' · '+doc.page_count+' pages</p><h3><a href="'+docLink(doc.document_id)+'">'+esc(doc.title)+'</a></h3><p>'+esc(doc.description||"No description supplied.")+'</p><small>'+esc(doc.author||"Author not recorded")+(doc.date?" · "+esc(doc.date):"")+'</small></div><a class="button secondary" href="'+docLink(doc.document_id)+'">Read PDF</a></article>';
  }
  function renderHome(){
    const counts=model.counts;
    const categories=model.categories.map(category=>{
      const count=model.documents.filter(doc=>doc.category===category).length;
      return '<a class="category-row" href="'+categoryLink(category)+'"><span class="category-mark">✦</span><span><strong>'+esc(category)+'</strong><small>'+count+' document'+(count===1?"":"s")+'</small></span><span class="row-arrow">›</span></a>';
    }).join("");
    return '<section class="hero"><div><div class="hero-kicker">OFFLINE COLLECTION · LOCAL EDITION</div><h1>ArchiveLab<span>'+esc(model.collection.title)+'</span></h1><p class="hero-copy">'+esc(model.collection.description)+'</p><div class="source-rule" aria-hidden="true"><i></i><i></i><i></i></div></div><aside class="hero-aside"><strong>'+(model.collection.demonstration?"Synthetic demonstration":"Local collection")+'</strong><p>PDF documents are read from this collection folder. Search and catalog data stay on this computer.</p><p>'+counts.documents+' documents · '+counts.pages+' pages · '+counts.categories+' categories</p></aside></section>'+
      '<form class="home-search" id="home-search"><label for="home-query">Search this collection</label><input class="search-input" id="home-query" placeholder="Title, phrase, or topic…" autocomplete="off"><button class="button" type="submit">Search</button></form>'+
      '<div class="home-lower"><section><div class="section-head"><div><p class="eyebrow">BROWSE</p><h2>Categories</h2><p>Open a category to see its documents.</p></div><a class="text-button" href="#library">Full library</a></div><div class="category-list">'+categories+'</div></section><section><p class="eyebrow">COLLECTION INDEX</p><div class="facts-list">'+fact("Documents",counts.documents)+fact("PDF pages",counts.pages)+fact("Categories",counts.categories)+fact("Search index","SQLite FTS5 · local")+'</div></section></div>'+
      '<section class="subsection"><div class="section-head"><div><p class="eyebrow">DOCUMENTS</p><h2>Collection contents</h2></div><a class="text-button" href="#library">Browse all</a></div><div class="document-list">'+model.documents.slice(0,5).map(documentRow).join("")+'</div></section>';
  }
  function renderLibrary(category=""){
    const docs=category?model.documents.filter(doc=>doc.category===category):model.documents;
    const tabs='<a class="'+(!category?"active":"")+'" href="#library">All</a>'+model.categories.map(c=>'<a class="'+(c===category?"active":"")+'" href="'+categoryLink(c)+'">'+esc(c)+'</a>').join("");
    const list=docs.map(documentRow).join("")||'<div class="empty-state">No documents are indexed for this category.</div>';
    return heading("COLLECTION INDEX",category||"Library",category?"Documents in this category.":"Browse the collection by category and document.")+'<nav class="module-tabs">'+tabs+'</nav><div class="document-list">'+list+'</div>';
  }
  function renderSearch(query){
    const selected=routeInfo().params.get("category")||"";
    const options='<option value="">All categories</option>'+model.categories.map(c=>'<option value="'+esc(c)+'">'+esc(c)+'</option>').join("");
    return heading("LOCAL FULL-TEXT SEARCH","Find in documents","Search the SQLite FTS5 index built from this collection. Queries stay on this computer.")+
      '<form class="search-panel search-form" id="search-form"><div class="field"><label for="search-query">Search terms</label><input class="search-input" id="search-query" value="'+esc(query)+'" maxlength="240" autocomplete="off"></div><div class="field"><label for="search-category">Category</label><select id="search-category">'+options+'</select></div><label class="checkline"><input type="checkbox" id="exact-phrase"> Exact phrase</label><button class="button" type="submit">Search</button></form><div id="search-error" class="search-error" hidden></div><div id="search-results"></div>';
  }
  function safeSnippet(value){
    const markStart=String.fromCharCode(30),markEnd=String.fromCharCode(31);
    let open=false;
    return String(value||"").split(/([\u001e\u001f])/).map(piece=>{
      if(piece===markStart){open=true;return "<mark>";}
      if(piece===markEnd){open=false;return "</mark>";}
      return esc(piece);
    }).join("");
  }
  function resultRow(result){
    return '<article class="result-item"><div><div class="result-title"><strong>'+esc(result.title)+'</strong><span>'+esc(result.category)+' · page '+result.page+'</span></div><p class="result-excerpt">'+safeSnippet(result.snippet)+'</p></div><a class="button secondary result-open" href="'+docLink(result.document_id,result.page)+'">Open page '+result.page+'</a></article>';
  }
  async function runSearch(query,params){
    const target=$("#search-results"),error=$("#search-error");
    if(!query.trim()){target.innerHTML="";error.textContent="Enter a search term.";error.hidden=false;return;}
    target.innerHTML='<p class="muted">Searching the local index…</p>';
    const request=new URLSearchParams({q:query,category:params.get("category")||"",exact:params.get("exact")||"0"});
    try{
      const data=await api("/api/search?"+request.toString());
      error.hidden=true;
      target.innerHTML='<div class="results-head"><strong>'+data.count+' result'+(data.count===1?"":"s")+'</strong><span class="fine-print">Page numbers come from extracted PDF pages.</span></div><div class="result-list">'+(data.results.map(resultRow).join("")||'<div class="empty-state">No matches for this query.</div>')+'</div>';
    }catch(err){error.textContent=err.message;error.hidden=false;target.innerHTML="";}
  }
  async function saveState(value){
    const data=await api("/api/state",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(value)});
    state=data.state;return state;
  }
  function notify(message){
    const toast=$("#toast");toast.textContent=message;toast.classList.add("visible");
    clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast.classList.remove("visible"),2600);
  }
  function renderReader(id,requestedPage){
    const doc=byId(id);
    if(!doc){view.innerHTML='<div class="empty-state"><h1>Document not found</h1><p>This identifier is not in the configured collection.</p><a class="button secondary" href="#library">Return to library</a></div>';return;}
    const page=Math.min(Math.max(Number(requestedPage)||1,1),Number(doc.page_count)||1);
    const metadata=(model.collection.metadata_fields||[]).map(field=>{
      const value=doc[field.key]!==undefined?doc[field.key]:(doc.metadata||{})[field.key];
      return value===null||value===undefined||value===""?"":fact(field.label,Array.isArray(value)?value.join(", "):value);
    }).join("");
    const favorite=state.favorites.includes(id);
    view.innerHTML='<div class="reader-header"><div class="reader-title"><p class="eyebrow">'+esc(doc.category)+'</p><h1>'+esc(doc.title)+'</h1><p>'+doc.page_count+' pages · '+esc(doc.revision||"revision not recorded")+' · Original PDF</p></div><div class="reader-actions"><button class="button quiet" id="favorite-toggle">'+(favorite?"★ Saved":"☆ Save")+'</button><button class="button quiet" id="metadata-toggle">Details</button></div></div>'+
      '<div class="reader-grid"><div class="reader-main"><div class="reader-toolbar"><div class="reader-toolbar-group"><button id="page-prev" aria-label="Previous page">‹</button><label class="visually-hidden" for="page-number">Page</label><input id="page-number" type="number" min="1" max="'+doc.page_count+'" value="'+page+'"><span>of '+doc.page_count+'</span><button id="page-next" aria-label="Next page">›</button><button id="go-page">Go</button></div><div class="reader-toolbar-group"><button id="bookmark-page">＋ Bookmark</button></div></div><div class="pdf-stage"><iframe title="'+esc(doc.title)+'" id="pdf-frame" src="/api/media?id='+encodeURIComponent(id)+'#page='+page+'&zoom=page-fit"></iframe></div></div>'+
      '<aside class="reader-aside" id="reader-aside"><h3>Document details</h3><div class="reader-mobile-details">'+fact("Category",doc.category)+fact("Pages",doc.page_count)+fact("SHA-256",doc.sha256)+'</div><div class="facts-list">'+metadata+fact("Path",doc.path)+fact("SHA-256",doc.sha256)+'</div><p class="reader-note">'+esc(doc.description||"No description supplied.")+'</p><a class="inline-link" href="/api/media?id='+encodeURIComponent(id)+'" download>Save PDF</a><p class="fine-print">The PDF remains in its collection folder. The reader serves that file without altering it.</p></aside></div>';
    saveState(Object.assign({},state,{last_read:{document_id:id,page}})).catch(()=>{});
    const goPage=number=>go("read/"+encodeURIComponent(id)+"?page="+Math.min(Math.max(Number(number)||1,1),Number(doc.page_count)||1));
    $("#page-prev").onclick=()=>goPage(page-1);
    $("#page-next").onclick=()=>goPage(page+1);
    $("#go-page").onclick=()=>goPage($("#page-number").value);
    $("#page-number").onkeydown=e=>{if(e.key==="Enter")goPage(e.currentTarget.value);};
    $("#favorite-toggle").onclick=async()=>{
      const favorites=new Set(state.favorites);
      if(favorites.has(id))favorites.delete(id);else favorites.add(id);
      try{state=await saveState(Object.assign({},state,{favorites:Array.from(favorites)}));$("#favorite-toggle").textContent=favorites.has(id)?"★ Saved":"☆ Save";notify("Saved-document state updated.");}catch(e){notify(e.message);}
    };
    $("#bookmark-page").onclick=async()=>{
      const bookmarks=state.bookmarks.slice();
      if(!bookmarks.some(item=>item.document_id===id&&item.page===page))bookmarks.push({document_id:id,page,label:doc.title+" · p. "+page});
      try{await saveState(Object.assign({},state,{bookmarks}));notify("Reading bookmark saved.");}catch(e){notify(e.message);}
    };
    $("#metadata-toggle").onclick=()=>$("#reader-aside").classList.toggle("expanded");
  }
  function renderAbout(){
    return heading("ABOUT ARCHIVELAB","Private by design","A portable offline library for personal PDF collections.")+
      '<section class="integrity-panel"><p>ArchiveLab runs a small Python server on 127.0.0.1. It uses SQLite FTS5 for local full-text search and the browser built-in PDF viewer. No telemetry, accounts, AI service, or CDN is part of the runtime.</p><p>PDF text is extracted when you rebuild the index. The local catalog stores relative paths, metadata, page counts, and SHA-256 hashes. Reading state stays in a separate state folder.</p><p>Import PDFs with optional .metadata.json sidecars by running scripts/rebuild_index.py, then point config.json at that folder.</p><p class="fine-print">The separate static preview is a limited demonstration with prebuilt synthetic data, not the full Python and SQLite application.</p></section>';
  }
  function render(){
    if(!model)return;
    const route=routeInfo();
    document.body.classList.toggle("reader-mode",route.name==="read");
    document.querySelectorAll(".primary-nav a").forEach(a=>a.classList.toggle("active",a.dataset.nav===route.name));
    if(route.name==="home")view.innerHTML=renderHome();
    else if(route.name==="library")view.innerHTML=renderLibrary();
    else if(route.name==="category")view.innerHTML=renderLibrary(route.arg);
    else if(route.name==="search"){
      const query=route.params.get("q")||"";
      view.innerHTML=renderSearch(query);
      $("#search-category").value=route.params.get("category")||"";
      $("#exact-phrase").checked=route.params.get("exact")==="1";
      $("#search-form").onsubmit=e=>{
        e.preventDefault();
        const p=new URLSearchParams({q:$("#search-query").value,category:$("#search-category").value,exact:$("#exact-phrase").checked?"1":"0"});
        go("search?"+p.toString());
      };
      if(query)runSearch(query,route.params);
    }else if(route.name==="read")renderReader(route.arg,route.params.get("page"));
    else if(route.name==="about")view.innerHTML=renderAbout();
    else view.innerHTML=renderHome();
    view.setAttribute("aria-busy","false");
  }
  $("#menu-toggle").onclick=()=>{
    const nav=$("#primary-nav"),open=nav.classList.toggle("open");
    $("#menu-toggle").setAttribute("aria-expanded",String(open));
  };
  document.addEventListener("submit",event=>{
    if(event.target.id==="home-search"){event.preventDefault();go("search?q="+encodeURIComponent($("#home-query").value));}
  });
  window.addEventListener("hashchange",render);
  const dialog=$("#state-dialog");
  $("#state-tools").onclick=async()=>{
    try{
      state=await api("/api/state");
      $("#state-summary").textContent=state.favorites.length+" saved document(s) · "+state.bookmarks.length+" bookmark(s)"+(state.last_read?" · resume at page "+state.last_read.page:"");
      const rows=state.favorites.map(id=>{const doc=byId(id);return doc?'<li><a href="'+docLink(id)+'">'+esc(doc.title)+'</a></li>':"";}).join("");
      $("#personal-items").innerHTML=rows?'<ul>'+rows+'</ul>':'<p class="fine-print">No saved documents yet.</p>';
      dialog.showModal();
    }catch(e){notify(e.message);}
  };
  $("#state-close").onclick=()=>dialog.close();
  $("#clear-state").onclick=async()=>{
    try{state=await saveState({last_read:null,favorites:[],bookmarks:[]});dialog.close();notify("Reading state cleared.");}
    catch(e){notify(e.message);}
  };
  api("/api/bootstrap").then(data=>{model=data;state=data.state;render();}).catch(error=>{
    view.innerHTML='<div class="empty-state"><p class="eyebrow">LOCAL COLLECTION</p><h1>Collection unavailable</h1><p>'+esc(error.message)+'</p><p>Check config.json and rebuild the index if needed.</p></div>';
    view.setAttribute("aria-busy","false");
  });
})();
