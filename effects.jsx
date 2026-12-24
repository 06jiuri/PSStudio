// adobe-mcp AM_HELPERS, MIT, see licenses/adobe-mcp.txt

var __id = function (s) { return s.charAt(0) === "@" ? app.charIDToTypeID(s.substring(1)) : app.stringIDToTypeID(s); };
var __amRef = function (parts) {
  var r = new ActionReference();
  for (var i = 0; i < parts.length; i++) {
    var p = parts[i];
    if (p[0] === "class") r.putClass(__id(p[1]));
    else if (p[0] === "enum") r.putEnumerated(__id(p[1]), __id(p[2]), __id(p[3]));
    else if (p[0] === "prop") r.putProperty(__id(p[1]), __id(p[2]));
    else if (p[0] === "id") r.putIdentifier(__id(p[1]), p[2]);
    else throw new Error("Unknown reference form " + p[0]);
  }
  return r;
};
var __amPut = function (d, k, e) {
  var t = e[0], v = e[1], bare = k === null;
  if (t === "b") { if (bare) d.putBoolean(v); else d.putBoolean(k, v); }
  else if (t === "i") { if (bare) d.putInteger(v); else d.putInteger(k, v); }
  else if (t === "d") { if (bare) d.putDouble(v); else d.putDouble(k, v); }
  else if (t === "u") { if (bare) d.putUnitDouble(__id(e[2]), v); else d.putUnitDouble(k, __id(e[2]), v); }
  else if (t === "s") { if (bare) d.putString(v); else d.putString(k, v); }
  else if (t === "e") { if (bare) d.putEnumerated(__id(v[0]), __id(v[1])); else d.putEnumerated(k, __id(v[0]), __id(v[1])); }
  else if (t === "c") { if (bare) d.putClass(__id(v)); else d.putClass(k, __id(v)); }
  else if (t === "o") { if (bare) d.putObject(__id(v[0]), __amDesc(v[1])); else d.putObject(k, __id(v[0]), __amDesc(v[1])); }
  else if (t === "l") { if (bare) d.putList(__amList(v)); else d.putList(k, __amList(v)); }
  else if (t === "r") { if (bare) d.putReference(__amRef(v)); else d.putReference(k, __amRef(v)); }
  else throw new Error("Unknown descriptor value type " + t);
};
var __amDesc = function (entries) {
  var d = new ActionDescriptor();
  for (var i = 0; i < entries.length; i++) __amPut(d, __id(entries[i][0]), entries[i][1]);
  return d;
};
var __amList = function (items) {
  var l = new ActionList();
  for (var i = 0; i < items.length; i++) __amPut(l, null, items[i]);
  return l;
};
var __amDo = function (event, entries) { return app.executeAction(__id(event), __amDesc(entries), DialogModes.NO); };
