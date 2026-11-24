const fs=require('fs'); let src=fs.readFileSync(process.argv[2],'utf8');
global.HTMLElement=class{ attachShadow(){ this.shadowRoot={innerHTML:'',querySelectorAll:()=>[]}; return this.shadowRoot; } };
global.customElements={define(n,c){global.CardClass=c;}}; global.window={customCards:[]}; global.document={};
eval(src.replace('customElements.define("frank-invoices-card", FrankInvoicesCard);','global.CardClass=FrankInvoicesCard;'));
for (const lang of ['nl','en']) for (const scenario of ['full','empty']) {
  const c=new CardClass(); c.setConfig({entity:'sensor.x',language:lang});
  const list = scenario==='full' ? [
    {id:'1',date:'2026-11-11',period:'December 2026',total:537.83,cached:true,downloaded:false},
    {id:'2',date:'2026-10-22',period:'September 2026',total:-1.36,cached:true,downloaded:true},
    {id:'3',date:'2026-10-11',period:'November 2026',total:411.14,cached:false,downloaded:false}] : [];
  c.hass={language:'en-GB',states:{'sensor.x':{last_updated:'a',state:'3',attributes:{entry_id:'e',current_id:'3',upcoming_id:'1',invoices:list}}}};
  const html=c.shadowRoot.innerHTML;
  const bad=(html.match(/\$\{[^}]*\}|undefined|NaN|\[object/g)||[]);
  console.log(lang,scenario,'len',html.length,'unresolved:',bad.length, bad.slice(0,3), scenario==='full'?html.includes(lang==='nl'?'Kortingsfactuur':'Credit invoice'):'');
}
