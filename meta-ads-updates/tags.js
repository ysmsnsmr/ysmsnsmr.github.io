(async function () {
  "use strict";
  const locale = document.documentElement.lang === "ja" ? "ja" : "en";
  const status = document.querySelector("#tags-status");
  const list = document.querySelector("#tags-list");
  const ja = locale === "ja";
  if (!window.MetaAdsPins) {
    status.textContent = ja ? "再読み込みしてください。" : "Please reload the page.";
    return;
  }
  const draft = MetaAdsPins.read();
  const editor = document.createElement("section");
  editor.id = "editor";
  editor.innerHTML = ja
    ? '<h2>よく使うタグ <small></small></h2><p>ピンで追加、×で解除。選んだ順に最大5件までTOPに表示します。</p><div id="chosen"></div><div class="bar"><button id="reset">初期設定に戻す</button><button id="save">保存して一覧へ</button></div><p role="status" id="hint"></p>'
    : '<h2>Favorite tags <small></small></h2><p>Pin up to five tags in order. Press × to remove.</p><div id="chosen"></div><div class="bar"><button id="reset">Restore defaults</button><button id="save">Save and return</button></div><p role="status" id="hint"></p>';
  status.before(editor);
  const hint=editor.querySelector("#hint"), chosen=editor.querySelector("#chosen");
  const controls=new Map();
  function paint(message=""){
    editor.querySelector("small").textContent=draft.length+" / 5";
    hint.textContent=message;
    chosen.replaceChildren();
    if(!draft.length) chosen.textContent=ja?"「すべてのタグ」のみ表示します":"Only All tags will appear";
    draft.forEach((id,i)=>{
      const name=MetaAdsTags.tags.find(t=>t.id===id)[locale];
      const chip=document.createElement("button");
      chip.className="tag-chip";
      chip.textContent=name+"  ×";
      chip.setAttribute("aria-label",ja?name+"を解除":"Remove "+name);
      chip.onclick=()=>{
        draft.splice(i,1); paint();
        (chosen.children[i]||chosen.lastElementChild||editor.querySelector("#reset")).focus();
      };
      chosen.append(chip);
    });
    controls.forEach((btn,id)=>btn.setAttribute("aria-pressed",String(draft.includes(id))));
  }
  editor.querySelector("#reset").onclick=()=>{
    draft.splice(0,5,...MetaAdsPins.defaults);
    paint(ja?"初期の5件を選択しました。保存すると反映されます。":"Save to apply defaults.");
  };
  editor.querySelector("#save").onclick=()=>{
    try{localStorage.setItem(MetaAdsPins.key,JSON.stringify(draft)); location.assign("./")}
    catch{hint.textContent=ja?"保存できません。ブラウザの設定をご確認ください。":"Storage unavailable."}
  };
  paint();
  try {
    const response = await fetch(locale === "ja" ? "../personal-feed.json" : "./personal-feed.json", { cache: "no-store" });
    if (!response.ok) throw new Error("Feed unavailable");
    const report = await response.json();
    if (!Array.isArray(report.items) || !window.MetaAdsTags) throw new Error("Invalid feed");
    for (const tag of window.MetaAdsTags.tags) {
      const count = report.items.filter((item) => window.MetaAdsTags.matches(item, tag.id)).length;
      const item = document.createElement("li");
      const link = document.createElement("a");
      const name = document.createElement("span");
      const quantity = document.createElement("span");
      link.href = `./?tag=${encodeURIComponent(tag.id)}`;
      name.textContent = tag[locale];
      quantity.textContent = locale === "ja" ? `${count}件` : `${count} ${count === 1 ? "item" : "items"}`;
      quantity.className = "tag-count";
      link.append(name, quantity); item.append(link); list.append(item);
      const pin=document.createElement("button");
      pin.className="pin";
      pin.setAttribute("aria-label",ja?tag.ja+"のピン留め":"Pin "+tag.en);
      pin.innerHTML='<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><g transform="rotate(35 12 12)"><path d="M6 3h12l-2 2v6l3 3v1H5v-1l3-3V5z"/><path d="M12 15v7"/></g></svg>';
      pin.onclick=()=>{
        const i=draft.indexOf(tag.id);
        if(i>=0) draft.splice(i,1);
        else if(draft.length<5) draft.push(tag.id);
        else {
          paint(ja?"5件選択中です。先に1件解除してください。":"Remove a tag before adding another.");
          editor.scrollIntoView({block:"center"});
          chosen.firstElementChild.focus({preventScroll:true});
          return;
        }
        paint();
      };
      controls.set(tag.id,pin);
      item.prepend(pin);
    }
    paint();
    status.textContent = locale === "ja" ? `${window.MetaAdsTags.tags.length}タグ・現在の掲載記事が対象` : `${window.MetaAdsTags.tags.length} tags · Current published items`;
  } catch {
    status.textContent = locale === "ja" ? "タグを読み込めませんでした。時間をおいて再度お試しください。" : "Could not load tags. Please try again later.";
  }
})();
