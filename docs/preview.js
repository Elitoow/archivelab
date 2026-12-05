(() => {
  "use strict";
  const $=s=>document.querySelector(s);
  const normalize=value=>String(value||"").normalize("NFKC").toLocaleLowerCase();
  let data=null;
  function text(tag,value,className){
    const node=document.createElement(tag);node.textContent=String(value??"");
    if(className)node.className=className;return node;
  }
  function link(value,label,classes){
    const node=document.createElement("a");node.href=value;node.textContent=label;
    node.target="_blank";node.rel="noopener noreferrer";if(classes)node.className=classes;return node;
  }
  function highlight(node,source,query){
    const normalized=normalize(source),needle=normalize(query);
    if(!needle){node.textContent=source;return;}
    const at=normalized.indexOf(needle);
    if(at<0){node.textContent=source;return;}
    node.append(document.createTextNode(source.slice(0,at)));
    const mark=document.createElement("mark");mark.textContent=source.slice(at,at+query.length);node.append(mark);
    node.append(document.createTextNode(source.slice(at+query.length)));
  }
  function renderCategories(){
    const nav=$("#categories");nav.replaceChildren();
    data.categories.forEach(category=>{
      const button=document.createElement("button");button.className="category-chip";button.textContent=category;
      button.onclick=()=>{$("#category").value=category;render();};nav.append(button);
    });
  }
  function render(){
    const query=$("#query").value.trim(),category=$("#category").value,exact=$("#exact").checked;
    const terms=normalize(query).split(/\s+/).filter(Boolean);
    const output=[];
    data.documents.forEach(doc=>{
      if(category&&doc.category!==category)return;
      doc.pages.forEach(page=>{
        const content=normalize(page.text);
        const matched=exact?content.includes(normalize(query)):terms.length>0&&terms.every(term=>content.includes(term));
        if(!matched)return;
        output.push({doc,page});
      });
    });
    $("#results").replaceChildren();
    $("#results-label").textContent=query?output.length+" matching page(s)":"COLLECTION CONTENTS";
    if(!query){
      data.documents.forEach(doc=>$("#results").append(documentCard(doc)));
      return;
    }
    if(!output.length){$("#results").append(text("p","No matching text in the synthetic collection.","empty"));return;}
    output.slice(0,100).forEach(({doc,page})=>{
      const card=document.createElement("article");card.className="result";
      const title=text("h3",doc.title);const meta=text("p",doc.category+" · page "+page.page,"meta");
      const excerpt=text("p","","excerpt");highlight(excerpt,page.text,query);
      card.append(title,meta,excerpt,link(doc.pdf_url+"#page="+page.page,"Open synthetic PDF · page "+page.page,"pdf-link"));
      $("#results").append(card);
    });
  }
  function documentCard(doc){
    const card=document.createElement("article");card.className="result";
    card.append(text("p",doc.category,"meta"),text("h3",doc.title),text("p",doc.description||"Synthetic document.","excerpt"));
    card.append(link(doc.pdf_url,"Read synthetic PDF","pdf-link"));return card;
  }
  fetch("demo-index.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("Synthetic preview data could not be loaded.");return r.json();}).then(value=>{
    data=value;
    $("#collection-title").textContent=value.title;
    $("#collection-description").textContent=value.description;
    $("#doc-count").textContent=value.documents.length;
    $("#page-count").textContent=value.documents.reduce((n,d)=>n+d.page_count,0);
    $("#category-count").textContent=value.categories.length;
    value.categories.forEach(category=>{const option=document.createElement("option");option.value=category;option.textContent=category;$("#category").append(option);});
    renderCategories();render();
  }).catch(error=>{$("#collection-title").textContent="Preview unavailable";$("#results").append(text("p",error.message,"empty"));});
  $("#search-button").onclick=render;
  $("#query").onkeydown=e=>{if(e.key==="Enter")render();};
  $("#category").onchange=render;
  $("#exact").onchange=render;
})();
