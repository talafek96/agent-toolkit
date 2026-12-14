// photoshop-use helper library (ExtendScript, ES3). Include it from your own script with an
// ABSOLUTE path on the first line:
//   //@include "/abs/path/to/scripts/ps.jsx"
// Everything here works on app.activeDocument (`d`). All sizes are pixels.
// The script's last expression is what run.sh prints, so end scripts with a short report string.

app.displayDialogs = DialogModes.NO;
app.preferences.rulerUnits = Units.PIXELS;
if (app.documents.length == 0) throw new Error("photoshop-use: no document is open (open one first)");
var d = app.activeDocument, W = d.width.as("px"), H = d.height.as("px");

function c(x){return charIDToTypeID(x)}
function s(x){return stringIDToTypeID(x)}
function rgb(r,g,b){var x=new ActionDescriptor(); x.putDouble(c("Rd  "),r); x.putDouble(c("Grn "),g); x.putDouble(c("Bl  "),b); return x;}

// ---------- layers: ids, selection, listing ----------
function curId(){var r=new ActionReference(); r.putProperty(c("Prpr"),s("layerID")); r.putEnumerated(c("Lyr "),c("Ordn"),c("Trgt")); return executeActionGet(r).getInteger(s("layerID"));}
function idOf(l){d.activeLayer=l; return curId();}
function selId(id){var r=new ActionReference(); r.putIdentifier(c("Lyr "),id); var a=new ActionDescriptor(); a.putReference(c("null"),r); a.putBoolean(c("MkVs"),false); executeAction(c("slct"),a,DialogModes.NO);}
function selMore(id){var r=new ActionReference(); r.putIdentifier(c("Lyr "),id); var a=new ActionDescriptor(); a.putReference(c("null"),r); a.putEnumerated(s("selectionModifier"),s("selectionModifierType"),s("addToSelection")); a.putBoolean(c("MkVs"),false); executeAction(c("slct"),a,DialogModes.NO);}
// Find a layer or group by name anywhere in the tree (first match, depth-first).
// kind: "layer" = pixel/adjustment/smart-object layers only, "group" = groups only, omitted = either.
// Composites often have a group and the layer inside it with the same name ("Subject" > "Subject"):
// pass "layer" when you need pixels (transparency, masks), "group" when you mean the folder.
function findLayer(name, kind, parent){parent=parent||d;
  for(var i=0;i<parent.layers.length;i++){var l=parent.layers[i], isG=(l.typename=="LayerSet");
    if(l.name==name && (!kind || (kind=="group")==isG)) return l;
    if(isG){var r=findLayer(name,kind,l); if(r) return r;}}
  return null;}
function _g(f){try{return f()}catch(e){return "?"}}
// Tree as text: index, name, type/kind, clipped, blend, opacity, visible.
function listLayers(parent, ind){parent=parent||d; ind=ind||""; var out="";
  for(var i=0;i<parent.layers.length;i++){var l=parent.layers[i];
    out+=ind+i+": "+l.name+" ["+(l.typename=="LayerSet"?"group":String(_g(function(){return l.kind})).replace("LayerKind.",""))
      +(l.typename=="ArtLayer"&&_g(function(){return l.grouped})===true?", clipped":"")+", "+String(l.blendMode).replace("BlendMode.","")
      +", "+Math.round(l.opacity)+"%"+(l.visible?"":", HIDDEN")+"]\n";
    if(l.typename=="LayerSet") out+=listLayers(l, ind+"   ");}
  return out;}
function docInfo(){return d.name+" "+W+"x"+H+" px, "+d.resolution+" ppi, "+String(d.mode).replace("DocumentMode.","")+", "+String(d.bitsPerChannel).replace("BitsPerChannelType.","")+" bit";}

// ---------- clipping guard ----------
// Some operations (duplicate, ungroup, moving layers, grouped=false nearby) silently unclip the
// user's clipped layers. Take a snapshot before you change anything and check it at the end.
function _layerExists(id){try{var r=new ActionReference(); r.putIdentifier(c("Lyr "),id); executeActionGet(r); return true;}catch(e){return false;}}
// Records ids without leaving the selection on them: the active layer is put back afterwards, so a script can
// then delete its own groups (deleting a group that holds the active layer can fail with "Select is not
// currently available").
function clipSnapshot(parent, acc){var top=!acc; parent=parent||d; acc=acc||[]; var keep=null;
  if(top){try{keep=curId();}catch(e){}}
  for(var i=0;i<parent.layers.length;i++){var l=parent.layers[i];
    if(l.typename=="LayerSet") clipSnapshot(l,acc); else if(_g(function(){return l.grouped})===true) acc.push(idOf(l));}
  if(top&&keep!==null){try{selId(keep);}catch(e){}}
  return acc;}
// Re-clips anything from the snapshot that lost its clipping; returns a report. Layers deleted since the
// snapshot (e.g. your own earlier group you replaced) are skipped.
function clipRestore(ids){var fixed=[]; for(var i=0;i<ids.length;i++){if(!_layerExists(ids[i])) continue; selId(ids[i]); var l=d.activeLayer; if(!l.grouped){l.grouped=true; fixed.push(l.name);}}
  return fixed.length?("re-clipped: "+fixed.join(", ")):"clipping intact";}

// ---------- selections and masks ----------
function _trsp(id){var t=new ActionReference(); t.putEnumerated(c("Chnl"),c("Chnl"),c("Trsp")); t.putIdentifier(c("Lyr "),id); return t;}
function _fsel(){var r=new ActionReference(); r.putProperty(c("Chnl"),c("fsel")); return r;}
// Selection = a layer's transparency (like Cmd-click on its thumbnail). add/sub/int combine.
function loadT(id){var a=new ActionDescriptor(); a.putReference(c("null"),_fsel()); a.putReference(c("T   "),_trsp(id)); executeAction(c("setd"),a,DialogModes.NO);}
function addT(id){var a=new ActionDescriptor(); a.putReference(c("null"),_trsp(id)); a.putReference(c("T   "),_fsel()); executeAction(c("Add "),a,DialogModes.NO);}
function subT(id){var a=new ActionDescriptor(); a.putReference(c("null"),_trsp(id)); a.putReference(c("From"),_fsel()); executeAction(c("Sbtr"),a,DialogModes.NO);}
function intT(id){var a=new ActionDescriptor(); a.putReference(c("null"),_trsp(id)); a.putReference(c("With"),_fsel()); executeAction(c("Intr"),a,DialogModes.NO);}
// Ids of the clipped layers directly above the active layer (its clipping chain). Mask operations on the base
// layer (deleteMask + make mask) can unclip them; _chainRestore puts them back.
function _chainAbove(){var ids=[]; try{var a=d.activeLayer, p=a.parent, k=-1; for(var i=0;i<p.layers.length;i++){if(p.layers[i].id==a.id){k=i;break;}}
  for(var j=k-1;j>=0;j--){var L=p.layers[j]; if(L.typename!="LayerSet" && _g(function(){return L.grouped})===true) ids.push(L.id); else break;}}catch(e){} return ids;}
function _chainRestore(ids, baseId){for(var i=ids.length-1;i>=0;i--){try{selId(ids[i]); if(!d.activeLayer.grouped) _clipActive();}catch(e){}} if(baseId!==undefined) selId(baseId);}
// Layer mask on the ACTIVE layer or group: from the selection / white / removed.
function maskFromSel(){var _ch=_chainAbove(), _b=curId(); _deleteMaskRaw(); var a=new ActionDescriptor(); a.putClass(c("Nw  "),c("Chnl")); var r=new ActionReference(); r.putEnumerated(c("Chnl"),c("Chnl"),c("Msk ")); a.putReference(c("At  "),r); a.putEnumerated(c("Usng"),c("UsrM"),c("RvlS")); executeAction(c("Mk  "),a,DialogModes.NO); _chainRestore(_ch,_b);}
function revealAll(){var _ch=_chainAbove(), _b=curId(); _deleteMaskRaw(); var a=new ActionDescriptor(); a.putClass(c("Nw  "),c("Chnl")); var r=new ActionReference(); r.putEnumerated(c("Chnl"),c("Chnl"),c("Msk ")); a.putReference(c("At  "),r); a.putEnumerated(c("Usng"),c("UsrM"),c("RvlA")); executeAction(c("Mk  "),a,DialogModes.NO); _chainRestore(_ch,_b);}
function deleteMask(){var _ch=_chainAbove(), _b=curId(); _deleteMaskRaw(); _chainRestore(_ch,_b);}
function _deleteMaskRaw(){try{var a=new ActionDescriptor(),r=new ActionReference(); r.putEnumerated(c("Chnl"),c("Chnl"),c("Msk ")); a.putReference(c("null"),r); executeAction(c("Dlt "),a,DialogModes.NO);}catch(e){}}

// Bring a PNG (made by masks.py, EXACTLY W x H, mask stored in its alpha) in as a temporary
// top layer. Returns its id; remove it with removeId(id) when done.
function importPng(path){var f=new File(path); if(!f.exists) throw new Error("importPng: missing "+path);
  var main=d, md=app.open(f);
  if(Math.round(md.width.as("px"))!=Math.round(W)||Math.round(md.height.as("px"))!=Math.round(H)){md.close(SaveOptions.DONOTSAVECHANGES); app.activeDocument=main; throw new Error("importPng: "+path+" is not "+W+"x"+H);}
  md.activeLayer.duplicate(main, ElementPlacement.PLACEATBEGINNING); md.close(SaveOptions.DONOTSAVECHANGES); app.activeDocument=main;
  var l=main.layers[0]; l.name="tmp import (photoshop-use)"; if(l.grouped) l.grouped=false; return idOf(l);}
function removeId(id){selId(id); d.activeLayer.remove();}
// Put a PNG's alpha on targetId as its layer mask. Optional: intersect with layers' transparency
// (e.g. the subject cut-out) so the effect cannot spill outside them.
function maskFromPng(path, targetId, intersectIds){d.selection.deselect(); var t=importPng(path); loadT(t);
  if(intersectIds) for(var i=0;i<intersectIds.length;i++) intT(intersectIds[i]);
  selId(targetId); maskFromSel(); d.selection.deselect(); removeId(t);}

// ---------- groups and adjustment layers ----------
// Groups the currently selected layers (use selId/selMore first). Returns the group id.
function groupSel(name){var a=new ActionDescriptor(); var r=new ActionReference(); r.putClass(s("layerSection")); a.putReference(c("null"),r);
  var f=new ActionReference(); f.putEnumerated(c("Lyr "),c("Ordn"),c("Trgt")); a.putReference(c("From"),f);
  var u=new ActionDescriptor(); u.putString(c("Nm  "),name); a.putObject(c("Usng"),s("layerSection"),u); executeAction(c("Mk  "),a,DialogModes.NO); return curId();}
// New adjustment layer directly ABOVE the active layer (so: select the layer you want it above,
// or a layer inside a group to land inside it). Returns its id.
// Clipping: pass clip=true to clip it to the layer below. Without it, it is clipped automatically when it lands
// inside an existing clipping chain (the layer right above it is clipped); otherwise that chain would now clip to
// the new layer and the new adjustment would grade everything below (seen: a whole photo turned matte).
function _aboveActive(){try{var a=d.activeLayer, p=a.parent; for(var i=0;i<p.layers.length;i++){if(p.layers[i].id==a.id) return i>0?p.layers[i-1]:null;}}catch(e){} return null;}
function mkAdj(name, typeId, typeDesc, clip){
  // Photoshop unclips the layer above when a new layer is inserted under it, so look BEFORE creating.
  var above=_aboveActive(); var chain=above && above.typename!="LayerSet" && _g(function(){return above.grouped})===true;
  var id=_mkAdjRaw(name,typeId,typeDesc); var l=d.activeLayer;
  if(clip===true || (clip!==false && chain)){selId(id); _clipActive();}
  if(chain){var aid=above.id; selId(aid); if(!d.activeLayer.grouped) _clipActive();}
  selId(id); return id;}
// Create Clipping Mask on the active layer (same as Alt-clicking the line below it).
function _clipActive(){var r=new ActionReference(); r.putEnumerated(c("Lyr "),c("Ordn"),c("Trgt")); var a=new ActionDescriptor(); a.putReference(c("null"),r); try{executeAction(c("GrpL"),a,DialogModes.NO);}catch(e){}}
function _mkAdjRaw(name, typeId, typeDesc){var a=new ActionDescriptor(); var r=new ActionReference(); r.putClass(c("AdjL")); a.putReference(c("null"),r);
  var u=new ActionDescriptor(); u.putString(c("Nm  "),name); u.putObject(c("Type"),typeId,typeDesc); a.putObject(c("Usng"),c("AdjL"),u); executeAction(c("Mk  "),a,DialogModes.NO); return curId();}
// Change an existing adjustment layer's settings (same descriptor builders as mkAdj).
function setAdj(id, typeId, typeDesc){selId(id); var a=new ActionDescriptor(),r=new ActionReference(); r.putEnumerated(c("AdjL"),c("Ordn"),c("Trgt")); a.putReference(c("null"),r); a.putObject(c("T   "),typeId,typeDesc); executeAction(c("setd"),a,DialogModes.NO);}
// Adjustment layer as the top layer INSIDE a group, even an empty one (uses a throwaway layer).
function mkAdjInGroup(group, name, typeId, typeDesc){var tmp=group.artLayers.add(); d.activeLayer=tmp; var id=mkAdj(name,typeId,typeDesc); tmp.remove(); return id;}
// Solid colour fill layer above the active layer. mode is a 4-char blend id: "Nrml","Scrn","Clr ","Mltp","SftL","Ovrl".
function mkSolid(name,col,mode,op){var a=new ActionDescriptor(); var r=new ActionReference(); r.putClass(s("contentLayer")); a.putReference(c("null"),r);
  var u=new ActionDescriptor(); u.putString(c("Nm  "),name); u.putEnumerated(c("Md  "),c("BlnM"),c(mode)); u.putUnitDouble(c("Opct"),c("#Prc"),op);
  var t=new ActionDescriptor(); t.putObject(c("Clr "),c("RGBC"),col); u.putObject(c("Type"),s("solidColorLayer"),t); a.putObject(c("Usng"),s("contentLayer"),u); executeAction(c("Mk  "),a,DialogModes.NO); return curId();}

// Descriptor builders. Use as mkAdj(name, c("Crvs"), curvesDesc(...)) etc.
// Curves: list of [channel, points]; channel "Cmps" (RGB), "Rd  ", "Grn ", "Bl  ". Points [[in,out],...] 0-255.
function curvesDesc(list){var t=new ActionDescriptor(); var l=new ActionList();
  for(var k=0;k<list.length;k++){var ca=new ActionDescriptor(); var cr=new ActionReference(); cr.putEnumerated(c("Chnl"),c("Chnl"),c(list[k][0])); ca.putReference(c("Chnl"),cr);
    var pl=new ActionList(), pts=list[k][1]; for(var i=0;i<pts.length;i++){var p=new ActionDescriptor(); p.putDouble(c("Hrzn"),pts[i][0]); p.putDouble(c("Vrtc"),pts[i][1]); pl.putObject(c("Pnt "),p);}
    ca.putList(c("Crv "),pl); l.putObject(c("CrvA"),ca);}
  t.putList(c("Adjs"),l); return t;}
// Color Balance: [cyan-red, magenta-green, yellow-blue] for shadows, midtones, highlights (-100..100). Type c("ClrB").
function colorBalanceDesc(sh,md,hi,preserveLum){var t=new ActionDescriptor(); var L=function(a){var l=new ActionList(); for(var i=0;i<3;i++) l.putInteger(a[i]); return l;};
  t.putList(c("ShdL"),L(sh)); t.putList(c("MdtL"),L(md)); t.putList(c("HghL"),L(hi)); t.putBoolean(c("PrsL"),preserveLum!==false); return t;}
// Hue/Saturation, master channel only. Type c("HStr").
function hueSatDesc(hue,sat,light){var t=new ActionDescriptor(); t.putBoolean(c("Clrz"),false); var l=new ActionList(); var h=new ActionDescriptor();
  h.putInteger(c("H   "),hue||0); h.putInteger(c("Strt"),sat||0); h.putInteger(c("Lght"),light||0); l.putObject(c("Hst2"),h); t.putList(c("Adjs"),l); return t;}
// Photo Filter with a custom colour. Type s("photoFilter") (a stringID; c("PhtF") fails with "Make is not available").
function photoFilterDesc(r,g,b,density,preserveLum){var t=new ActionDescriptor(); t.putObject(c("Clr "),c("RGBC"),rgb(r,g,b)); t.putInteger(c("Dnst"),density); t.putBoolean(c("PrsL"),preserveLum!==false); return t;}

// ---------- pixel layers, smart objects, paths ----------
// Convert the active layer to a smart object so filters stay editable (smart filters).
function toSmartObject(){executeAction(s("newPlacedLayer"), undefined, DialogModes.NO); return curId();}
// Path anchor coordinates in the DOM are in POINTS, not pixels. Convert before building a path,
// or strokes land in the wrong place or paint nothing.
function px2pt(v){return v*72/d.resolution;}

// ---------- output ----------
// JPEG copy of the full composite as the user sees it (visibility untouched). The document
// itself is not changed or renamed.
function saveJpg(path, quality){var o=new JPEGSaveOptions(); o.quality=quality||10; o.embedColorProfile=true; d.saveAs(new File(path),o,true,Extension.LOWERCASE); return path;}
// One layer's transparency as a black/white PNG (white = opaque), via a temporary document.
// Use it to compute masks (rim bands, edge falloffs) in masks.py; Photoshop's own Minimum/Maximum
// filters do nothing useful on an empty-transparent layer.
function exportAlpha(layerId, path){var main=d; d.selection.deselect();
  var tl=d.artLayers.add(); tl.name="tmp alpha (photoshop-use)"; tl.move(d, ElementPlacement.PLACEATBEGINNING); if(tl.grouped) tl.grouped=false; d.activeLayer=tl; loadT(layerId);
  var w=new SolidColor(); w.rgb.red=w.rgb.green=w.rgb.blue=255; d.selection.fill(w); d.selection.deselect();
  var nd=app.documents.add(UnitValue(W,"px"),UnitValue(H,"px"),d.resolution,"tmp alpha",NewDocumentMode.RGB,DocumentFill.TRANSPARENT);
  app.activeDocument=main; tl.duplicate(nd, ElementPlacement.PLACEATBEGINNING); tl.remove();
  app.activeDocument=nd; var b=nd.artLayers.add(); b.move(nd.layers[nd.layers.length-1],ElementPlacement.PLACEAFTER);
  nd.activeLayer=b; var k=new SolidColor(); k.rgb.red=k.rgb.green=k.rgb.blue=0; nd.selection.selectAll(); nd.selection.fill(k); nd.selection.deselect();
  nd.flatten(); nd.saveAs(new File(path),new PNGSaveOptions(),true); nd.close(SaveOptions.DONOTSAVECHANGES); app.activeDocument=main; return path;}
