/* lh-i18n.js: the app in six languages (2026-12-18): English, French, Spanish, Italian, Russian, Latvian.

   The words of the app are written in English everywhere (Forms, Python, these scripts). In another language,
   theme/assets/i18n-<lang>.js (built by tools/i18n/build.py from tools/i18n/<lang>.json) is loaded before the app
   starts and fills LH.I18N = {ui: {"English": "translation", "Read {0}": "Lire {0}"}, stories: {key: {title, plain,
   blurb, source, pages}}}. This file then
     - translates the page as it is drawn: text nodes and the placeholder / aria-label / title / alt attributes, by
       exact match, or by a template with {0} {1} for words with numbers or names inside ("Starring {0}");
       never inside SVG, canvas, inputs, [translate=no], the story text (.rd-text) or a hero's name (.lh-name);
     - gives LH.t("English") for words drawn on canvases (PDF, cartoons, gift card);
     - gives LH.storyText(key) for the stories' own words (the server sends them translated too, Stories.py).
   LH.lang is the language: the visitor's choice (UI.store "lang"), else the browser's, else English.
   LH.setLang(code) stores it and reloads. */
(function () {
  'use strict';
  var LH = window.LH = window.LH || {};
  LH.LANGS = [['en', 'English'], ['fr', 'Français'], ['es', 'Español'], ['it', 'Italiano'], ['ru', 'Русский'], ['lv', 'Latviešu']];
  var codes = LH.LANGS.map(function (l) { return l[0]; });
  function stored() { try { return JSON.parse(localStorage.getItem('littleherobooks.lang') || 'null'); } catch (e) { return null; } }
  function browser() {
    var ls = (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || 'en']);
    for (var i = 0; i < ls.length; i++) { var c = String(ls[i] || '').slice(0, 2).toLowerCase(); if (codes.indexOf(c) >= 0) return c; }
    return 'en';
  }
  var lang = stored();
  LH.lang = codes.indexOf(lang) >= 0 ? lang : browser();
  LH.I18N = LH.I18N || { ui: {}, stories: {} };
  LH.SPEECH = { en: 'en-GB', fr: 'fr-FR', es: 'es-ES', it: 'it-IT', ru: 'ru-RU', lv: 'lv-LV' };
  LH.speechLang = function () { return LH.SPEECH[LH.lang] || 'en-GB'; };
  LH.setLang = function (code) {
    if (codes.indexOf(code) < 0) return;
    try { localStorage.setItem('littleherobooks.lang', JSON.stringify(code)); } catch (e) {}
    location.reload();
  };
  document.documentElement.setAttribute('lang', LH.lang);
  // the dictionary, before the app draws anything (document.write keeps it in order with the other scripts)
  if (LH.lang !== 'en' && !LH.I18N.loaded) {
    var v = window.LH_I18N_V || {};
    document.write('<script src="_/theme/i18n-' + LH.lang + '.js?v=' + (v[LH.lang] || '0') + '"><\/script>');
    // the storyteller's recordings in this language, if there are any (tools/narrate/publish.py, lh-narrator.js)
    var nv = window.LH_NARR_V || {};
    if (nv[LH.lang]) document.write('<script src="_/theme/narration-' + LH.lang + '.js?v=' + nv[LH.lang] + '"><\/script>');
  }

  /* ------------------------------------------------------------------ lookups */
  var templates = null;
  function compile() {
    templates = [];
    var ui = LH.I18N.ui || {};
    Object.keys(ui).forEach(function (k) {
      if (k.indexOf('{0}') < 0) return;
      var parts = k.split(/\{(\d)\}/), re = '^', order = [];
      for (var i = 0; i < parts.length; i++) {
        if (i % 2) { re += '([\\s\\S]+?)'; order.push(+parts[i]); } else re += parts[i].replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      }
      templates.push({ re: new RegExp(re + '$'), order: order, to: ui[k] });
    });
  }
  LH.t = function (s) {
    if (LH.lang === 'en' || s == null) return s;
    var ui = LH.I18N.ui || {}, key = String(s), trimmed = key.trim();
    if (!trimmed) return s;
    var hit = ui[trimmed];
    if (hit == null) {
      if (!templates) compile();
      for (var i = 0; i < templates.length; i++) {
        var m = templates[i].re.exec(trimmed);
        if (m) {
          var vals = {}; templates[i].order.forEach(function (n, j) { vals[n] = LH.t(m[j + 1]); });
          hit = templates[i].to.replace(/\{(\d)\}/g, function (all, n) { return vals[n] != null ? vals[n] : all; });
          break;
        }
      }
    }
    if (hit == null && !LH.t._split) hit = bySentence(trimmed);
    if (hit == null) return s;
    return key.replace(trimmed, hit);  // keep the spaces around it
  };
  /* Text the code glues from several sentences ("3 of 9 pages are saved... They should be ready in 4 minutes."):
     translate each sentence on its own, and only if every one of them is known. */
  function bySentence(text) {
    var parts = text.match(/[^.!?]+[.!?]+(\s+|$)/g);
    if (!parts || parts.length < 2 || parts.join('') !== text) return null;
    var out = [];
    LH.t._split = true;
    try {
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i].trim(), tr = LH.t(p);
        if (tr === p) {  // one unknown sentence: leave the whole text in English
          LH.t._split = false; return null;
        }
        out.push(tr);
      }
    } finally { LH.t._split = false; }
    return out.join(' ');
  }
  LH.storyText = function (key) { return (LH.I18N.stories || {})[key] || null; };

  /* ------------------------------------------------------------------ the page */
  if (LH.lang === 'en') return;
  var SKIP = /^(SCRIPT|STYLE|TEXTAREA|INPUT|SELECT|OPTION|CODE|PRE|svg|SVG|CANVAS)$/;
  var ATTRS = ['placeholder', 'aria-label', 'title', 'alt', 'data-tooltip'];
  function skipped(el) {
    for (var e = el; e && e.nodeType === 1; e = e.parentNode) {
      if (SKIP.test(e.nodeName) || e.namespaceURI === 'http://www.w3.org/2000/svg') return true;
      if (e.getAttribute('translate') === 'no' || (e.classList && (e.classList.contains('rd-text') || e.classList.contains('lh-name') || e.classList.contains('ttl')))) return true;
      if (e.isContentEditable) return true;
    }
    return false;
  }
  function textNode(n) {
    var s = n.data;
    if (!s || !/[A-Za-z]/.test(s) || skipped(n.parentNode)) return;
    var t = LH.t(s);
    if (t !== s) n.data = t;
  }
  function attrs(el) {
    for (var i = 0; i < ATTRS.length; i++) {
      var a = ATTRS[i], v = el.getAttribute && el.getAttribute(a);
      if (v && /[A-Za-z]/.test(v)) { var t = LH.t(v); if (t !== v) el.setAttribute(a, t); }
    }
  }
  function walk(root) {
    if (root.nodeType === 3) { textNode(root); return; }
    if (root.nodeType !== 1 || skipped(root)) return;
    attrs(root);
    var w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, null), n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) textNode(n);
      else if (n.namespaceURI !== 'http://www.w3.org/2000/svg') attrs(n);
    }
  }
  function start() {
    walk(document.body);
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var m = list[i];
        if (m.type === 'childList') { for (var j = 0; j < m.addedNodes.length; j++) walk(m.addedNodes[j]); }
        else if (m.type === 'characterData') textNode(m.target);
        else if (m.type === 'attributes' && m.target.nodeType === 1 && !skipped(m.target)) attrs(m.target);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
