#!/usr/bin/env python3.12
"""
Visual CSL (Citation Style Language) Editor
A wxWidgets-based GUI editor for .csl XML files.

CSL is an XML-based language for describing citation and bibliography
formatting styles (e.g. APA, MLA, Chicago).

Usage:
    python3.12 csl_editor.py [file.csl]
"""

import sys
import os
import copy
from xml.etree import ElementTree as ET
from xml.dom import minidom
import wx
import wx.grid
import wx.stc
import wx.html
import wx.aui

# ──────────────────────────────────────────────────────────────────────────────
# CSL Schema – allowed children and attributes per element tag
# ──────────────────────────────────────────────────────────────────────────────

CSL_NS = "http://purl.org/net/xbiblio/csl"
DC_NS  = "http://purl.org/dc/terms/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"

# Map element tag → list of allowed attribute names (for the property panel)
ELEMENT_ATTRS = {
    "style": ["class", "version", "default-locale", "demote-non-dropping-particle",
              "initialize-with-hyphen", "page-range-format", "near-note-distance"],
    "info": [],
    "title": [],
    "title-short": [],
    "id": [],
    "link": ["href", "rel"],
    "author": [],
    "contributor": [],
    "name": ["and", "delimiter", "delimiter-precedes-et-al",
             "delimiter-precedes-last", "et-al-min", "et-al-use-first",
             "et-al-subsequent-min", "et-al-subsequent-use-first",
             "et-al-use-last", "initialize", "initialize-with",
             "name-as-sort-order", "sort-separator", "form", "prefix", "suffix"],
    "email": [],
    "uri": [],
    "category": ["citation-format", "field"],
    "summary": [],
    "published": [],
    "updated": [],
    "rights": ["license"],
    "locale": ["xml:lang"],
    "date": ["variable", "form", "date-parts", "prefix", "suffix", "delimiter",
             "name"],
    "date-part": ["name", "form", "prefix", "suffix", "range-delimiter"],
    "terms": [],
    "term": ["name", "form", "gender", "gender-form", "match"],
    "macro": ["name"],
    "citation": ["et-al-min", "et-al-use-first", "et-al-subsequent-min",
                 "et-al-subsequent-use-first", "et-al-use-last",
                 "disambiguate-add-names", "disambiguate-add-givenname",
                 "givenname-disambiguation-rule", "disambiguate-add-year-suffix",
                 "collapse", "year-suffix-delimiter", "after-collapse-delimiter",
                 "near-note-distance"],
    "bibliography": ["hanging-indent", "second-field-align", "line-spacing",
                     "entry-spacing", "subsequent-author-substitute",
                     "subsequent-author-substitute-rule"],
    "sort": [],
    "key": ["variable", "macro", "sort", "names-min", "names-use-first",
            "names-use-last"],
    "layout": ["delimiter", "prefix", "suffix"],
    "group": ["delimiter", "prefix", "suffix", "display"],
    "choose": [],
    "if": ["variable", "type", "position", "disambiguate", "locator",
           "is-numeric", "is-uncertain-date", "match"],
    "else-if": ["variable", "type", "position", "disambiguate", "locator",
                "is-numeric", "is-uncertain-date", "match"],
    "else": [],
    "text": ["variable", "macro", "value", "term", "form", "plural",
             "prefix", "suffix", "quotes", "strip-periods", "font-style",
             "font-variant", "font-weight", "text-decoration", "vertical-align",
             "display", "initialize-with"],
    "number": ["variable", "form", "prefix", "suffix", "display"],
    "names": ["variable", "delimiter", "prefix", "suffix", "display"],
    "et-al": ["term", "delimiter", "delimiter-precedes-et-al",
              "et-al-use-last"],
    "substitute": [],
    "label": ["variable", "form", "prefix", "suffix", "plural",
              "strip-periods", "font-style", "font-variant", "font-weight",
              "text-decoration", "vertical-align"],
}

# Allowed child tags per element
ELEMENT_CHILDREN = {
    "style":        ["info", "locale", "macro", "citation", "bibliography"],
    "info":         ["title", "title-short", "id", "link", "author",
                     "contributor", "category", "summary", "published",
                     "updated", "rights"],
    "author":       ["name", "email", "uri"],
    "contributor":  ["name", "email", "uri"],
    "locale":       ["date", "terms"],
    "terms":        ["term"],
    "term":         [],
    "date":         ["date-part"],
    "macro":        ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "citation":     ["sort", "layout"],
    "bibliography": ["sort", "layout"],
    "sort":         ["key"],
    "layout":       ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "group":        ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "choose":       ["if", "else-if", "else"],
    "if":           ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "else-if":      ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "else":         ["text", "date", "number", "names", "choose", "group",
                     "label"],
    "names":        ["name", "et-al", "label", "substitute"],
    "substitute":   ["names", "text"],
    "text":         [],
    "number":       [],
    "label":        [],
    "key":          [],
    "name":         [],
    "et-al":        [],
    "title":        [],
    "title-short":  [],
    "id":           [],
    "link":         [],
    "email":        [],
    "uri":          [],
    "category":     [],
    "summary":      [],
    "published":    [],
    "updated":      [],
    "rights":       [],
    "date-part":    [],
}

BLANK_CSL = '''\
<?xml version="1.0" encoding="utf-8"?>
<style xmlns="http://purl.org/net/xbiblio/csl"
       class="in-text" version="1.0" default-locale="en-US">
  <info>
    <title>New Style</title>
    <id>http://www.zotero.org/styles/new-style</id>
    <link href="http://www.zotero.org/styles/new-style" rel="self"/>
    <author>
      <name>Author Name</name>
      <email>author@example.com</email>
    </author>
    <category citation-format="author-date"/>
    <updated>2024-01-01T00:00:00+00:00</updated>
    <rights license="http://creativecommons.org/licenses/by-sa/3.0/">
      This work is licensed under a Creative Commons Attribution-ShareAlike 3.0 License
    </rights>
  </info>
  <macro name="author">
    <names variable="author">
      <name and="text" initialize-with=". " delimiter=", " delimiter-precedes-last="always"/>
      <label form="short" prefix=" (" suffix=")"/>
      <substitute>
        <names variable="editor"/>
        <text variable="title"/>
      </substitute>
    </names>
  </macro>
  <macro name="issued">
    <date variable="issued">
      <date-part name="year"/>
    </date>
  </macro>
  <citation et-al-min="3" et-al-use-first="1" disambiguate-add-year-suffix="true">
    <sort>
      <key macro="author"/>
      <key macro="issued"/>
    </sort>
    <layout prefix="(" suffix=")" delimiter="; ">
      <group delimiter=", ">
        <text macro="author"/>
        <text macro="issued"/>
      </group>
    </layout>
  </citation>
  <bibliography hanging-indent="true" entry-spacing="0">
    <sort>
      <key macro="author"/>
      <key macro="issued"/>
    </sort>
    <layout suffix=".">
      <group delimiter=". ">
        <text macro="author"/>
        <text macro="issued"/>
        <text variable="title"/>
        <text variable="container-title" font-style="italic"/>
      </group>
    </layout>
  </bibliography>
</style>
'''

# ──────────────────────────────────────────────────────────────────────────────
# Utility helpers
# ──────────────────────────────────────────────────────────────────────────────

def local_tag(elem):
    """Return the local tag name (strip namespace)."""
    tag = elem.tag
    if tag and tag[0] == "{":
        tag = tag.split("}", 1)[1]
    return tag


def pretty_xml(elem):
    """Return pretty-printed XML string for an ElementTree element."""
    raw = ET.tostring(elem, encoding="unicode")
    try:
        dom = minidom.parseString(raw)
        return dom.toprettyxml(indent="  ", encoding=None)
    except Exception:
        return raw


def strip_ns(xml_str):
    """Return an XML string with the default CSL namespace registered."""
    return xml_str


def parse_csl(xml_str):
    """Parse CSL XML string, return root Element or raise."""
    ET.register_namespace("", CSL_NS)
    ET.register_namespace("dc", DC_NS)
    ET.register_namespace("xsi", XSI_NS)
    return ET.fromstring(xml_str)


def elem_to_str(root):
    """Serialise an ElementTree element back to a pretty XML string."""
    ET.register_namespace("", CSL_NS)
    ET.register_namespace("dc", DC_NS)
    ET.register_namespace("xsi", XSI_NS)
    raw = ET.tostring(root, encoding="unicode", xml_declaration=False)
    try:
        dom = minidom.parseString(f'<?xml version="1.0" encoding="utf-8"?>\n' + raw)
        return dom.toprettyxml(indent="  ", newl="\n").replace(
            '<?xml version="1.0" ?>\n', '<?xml version="1.0" encoding="utf-8"?>\n'
        )
    except Exception:
        return raw


# ──────────────────────────────────────────────────────────────────────────────
# Colour / icon constants (drawn inline – no external images needed)
# ──────────────────────────────────────────────────────────────────────────────

TAG_COLOURS = {
    "style":        wx.Colour(0,  100, 200),
    "info":         wx.Colour(150, 60, 200),
    "macro":        wx.Colour(0,  140,  80),
    "citation":     wx.Colour(200, 100,  0),
    "bibliography": wx.Colour(180,  40, 40),
    "layout":       wx.Colour(50,  120, 200),
    "group":        wx.Colour(100, 100, 100),
    "choose":       wx.Colour(160, 130,  0),
    "names":        wx.Colour(30,  150, 130),
    "text":         wx.Colour(80,   80,  80),
    "date":         wx.Colour(180,  80, 160),
}

DEFAULT_TAG_COLOUR = wx.Colour(60, 60, 60)


def make_tag_bitmap(tag, size=16):
    """Create a small colour-coded square bitmap for the tree."""
    bmp = wx.Bitmap(size, size)
    dc = wx.MemoryDC(bmp)
    colour = TAG_COLOURS.get(tag, DEFAULT_TAG_COLOUR)
    dc.SetBackground(wx.Brush(wx.Colour(240, 240, 240)))
    dc.Clear()
    dc.SetBrush(wx.Brush(colour))
    dc.SetPen(wx.Pen(colour.ChangeLightness(70), 1))
    margin = 2
    dc.DrawRoundedRectangle(margin, margin, size - 2*margin, size - 2*margin, 2)
    dc.SelectObject(wx.NullBitmap)
    return bmp


# ──────────────────────────────────────────────────────────────────────────────
# AddElementDialog – choose which child tag to insert
# ──────────────────────────────────────────────────────────────────────────────

class AddElementDialog(wx.Dialog):
    def __init__(self, parent, allowed_children, title="Add Child Element"):
        super().__init__(parent, title=title, size=(300, 400),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.choice = None

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label="Select element type to add:"),
                  0, wx.ALL, 10)

        self.list = wx.ListBox(self, choices=sorted(allowed_children),
                               style=wx.LB_SINGLE)
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, self._on_ok)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        btn_sizer = wx.StdDialogButtonSizer()
        ok_btn = wx.Button(self, wx.ID_OK)
        ok_btn.SetDefault()
        btn_sizer.AddButton(ok_btn)
        btn_sizer.AddButton(wx.Button(self, wx.ID_CANCEL))
        btn_sizer.Realize()
        sizer.Add(btn_sizer, 0, wx.ALL | wx.EXPAND, 10)

        self.SetSizer(sizer)
        ok_btn.Bind(wx.EVT_BUTTON, self._on_ok)

    def _on_ok(self, event):
        idx = self.list.GetSelection()
        if idx != wx.NOT_FOUND:
            self.choice = self.list.GetString(idx)
            self.EndModal(wx.ID_OK)

    def get_choice(self):
        return self.choice


# ──────────────────────────────────────────────────────────────────────────────
# PropertiesPanel – attribute grid + text-content editor
# ──────────────────────────────────────────────────────────────────────────────

class PropertiesPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._elem = None
        self._change_callback = None
        self._rows = []  # list of (attr_name, TextCtrl)

        outer = wx.BoxSizer(wx.VERTICAL)

        # Element tag label
        self.tag_label = wx.StaticText(self, label="(no element selected)")
        font = self.tag_label.GetFont()
        font.SetPointSize(font.GetPointSize() + 1)
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        self.tag_label.SetFont(font)
        outer.Add(self.tag_label, 0, wx.ALL, 8)

        outer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 5)

        # Attributes grid (scrollable)
        self.attr_scroll = wx.ScrolledWindow(self, style=wx.VSCROLL)
        self.attr_scroll.SetScrollRate(0, 20)
        self.attr_sizer = wx.FlexGridSizer(cols=2, hgap=6, vgap=4)
        self.attr_sizer.AddGrowableCol(1, 1)
        self.attr_scroll.SetSizer(self.attr_sizer)
        outer.Add(wx.StaticText(self, label="Attributes:"), 0, wx.LEFT | wx.TOP, 8)
        outer.Add(self.attr_scroll, 3, wx.EXPAND | wx.ALL, 5)

        outer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 5)

        # Text content
        outer.Add(wx.StaticText(self, label="Text content:"), 0, wx.LEFT | wx.TOP, 8)
        self.text_ctrl = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER)
        self.text_ctrl.SetMinSize((-1, 70))
        self.text_ctrl.Bind(wx.EVT_TEXT, self._on_text_changed)
        outer.Add(self.text_ctrl, 1, wx.EXPAND | wx.ALL, 5)

        self.SetSizer(outer)

    def set_change_callback(self, cb):
        self._change_callback = cb

    def _notify(self):
        if self._change_callback:
            self._change_callback()

    def load_element(self, elem):
        """Populate the panel from an XML element."""
        self._elem = elem
        tag = local_tag(elem)
        self.tag_label.SetLabel(f"<{tag}>")

        # Rebuild attribute rows
        self.attr_sizer.Clear(True)
        self._rows = []

        known = ELEMENT_ATTRS.get(tag, [])
        # Also include any attributes already on the element that aren't in schema
        existing_keys = list(elem.attrib.keys())
        all_keys = list(known)
        for k in existing_keys:
            lk = k.split("}")[-1] if "}" in k else k
            if lk not in all_keys:
                all_keys.append(lk)

        for attr in all_keys:
            # Resolve namespace prefixes in attrib keys
            val = elem.attrib.get(attr, "")
            lbl = wx.StaticText(self.attr_scroll, label=attr + ":")
            lbl.SetForegroundColour(wx.Colour(80, 80, 80))
            tc = wx.TextCtrl(self.attr_scroll, value=val)
            tc.SetMinSize((120, -1))
            tc._attr_name = attr
            tc.Bind(wx.EVT_TEXT, self._on_attr_changed)
            self.attr_sizer.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)
            self.attr_sizer.Add(tc, 1, wx.EXPAND | wx.RIGHT, 4)
            self._rows.append((attr, tc))

        self.attr_scroll.FitInside()
        self.attr_scroll.Layout()

        # Text content
        self.text_ctrl.ChangeValue(elem.text or "")
        self.Layout()

    def clear(self):
        self._elem = None
        self.tag_label.SetLabel("(no element selected)")
        self.attr_sizer.Clear(True)
        self._rows = []
        self.attr_scroll.FitInside()
        self.text_ctrl.ChangeValue("")

    def _on_attr_changed(self, event):
        if self._elem is None:
            return
        tc = event.GetEventObject()
        attr = tc._attr_name
        value = tc.GetValue()
        if value:
            self._elem.set(attr, value)
        elif attr in self._elem.attrib:
            del self._elem.attrib[attr]
        self._notify()

    def _on_text_changed(self, event):
        if self._elem is None:
            return
        self._elem.text = self.text_ctrl.GetValue() or None
        self._notify()


# ──────────────────────────────────────────────────────────────────────────────
# XMLSourcePanel – syntax-coloured STC editor
# ──────────────────────────────────────────────────────────────────────────────

class XMLSourcePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._loading = False
        self._change_callback = None

        sizer = wx.BoxSizer(wx.VERTICAL)

        lbl_sizer = wx.BoxSizer(wx.HORIZONTAL)
        lbl_sizer.Add(wx.StaticText(self, label="XML Source"), 1,
                      wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 6)
        self.apply_btn = wx.Button(self, label="Apply Changes", size=(-1, 26))
        self.apply_btn.Bind(wx.EVT_BUTTON, self._on_apply)
        lbl_sizer.Add(self.apply_btn, 0, wx.RIGHT | wx.TOP | wx.BOTTOM, 4)
        sizer.Add(lbl_sizer, 0, wx.EXPAND)

        self.stc = wx.stc.StyledTextCtrl(self, style=wx.BORDER_SUNKEN)
        self._setup_stc()
        sizer.Add(self.stc, 1, wx.EXPAND)

        self.SetSizer(sizer)

    def _setup_stc(self):
        stc = self.stc
        stc.SetLexer(wx.stc.STC_LEX_XML)
        stc.SetTabWidth(2)
        stc.SetUseTabs(False)
        stc.SetIndent(2)
        stc.SetMarginType(0, wx.stc.STC_MARGIN_NUMBER)
        stc.SetMarginWidth(0, 40)
        stc.SetWrapMode(wx.stc.STC_WRAP_NONE)

        # Fonts
        mono = wx.Font(10, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL,
                       wx.FONTWEIGHT_NORMAL)
        for i in range(32):
            stc.StyleSetFont(i, mono)

        stc.StyleSetForeground(wx.stc.STC_H_DEFAULT,      wx.Colour(0, 0, 0))
        stc.StyleSetForeground(wx.stc.STC_H_TAG,          wx.Colour(0, 0, 200))
        stc.StyleSetForeground(wx.stc.STC_H_TAGUNKNOWN,   wx.Colour(200, 0, 0))
        stc.StyleSetForeground(wx.stc.STC_H_ATTRIBUTE,    wx.Colour(150, 0, 150))
        stc.StyleSetForeground(wx.stc.STC_H_ATTRIBUTEUNKNOWN, wx.Colour(200, 80, 0))
        stc.StyleSetForeground(wx.stc.STC_H_NUMBER,       wx.Colour(0, 150, 0))
        stc.StyleSetForeground(wx.stc.STC_H_DOUBLESTRING, wx.Colour(180, 0, 0))
        stc.StyleSetForeground(wx.stc.STC_H_SINGLESTRING, wx.Colour(180, 0, 0))
        stc.StyleSetForeground(wx.stc.STC_H_COMMENT,      wx.Colour(100, 120, 100))
        stc.StyleSetItalic(wx.stc.STC_H_COMMENT, True)
        stc.StyleSetForeground(wx.stc.STC_H_ENTITY,       wx.Colour(0, 150, 200))
        stc.StyleSetForeground(wx.stc.STC_H_XMLSTART,     wx.Colour(0, 100, 200))
        stc.StyleSetForeground(wx.stc.STC_H_XMLEND,       wx.Colour(0, 100, 200))
        stc.StyleSetBold(wx.stc.STC_H_TAG, True)

        stc.SetCaretLineVisible(True)
        stc.SetCaretLineBackground(wx.Colour(230, 240, 255))

    def set_change_callback(self, cb):
        self._change_callback = cb

    def set_xml(self, text):
        self._loading = True
        self.stc.SetValue(text)
        self._loading = False

    def get_xml(self):
        return self.stc.GetValue()

    def _on_apply(self, event):
        if self._change_callback:
            self._change_callback(self.stc.GetValue())


# ──────────────────────────────────────────────────────────────────────────────
# PreviewPanel – shows rendered citation/bibliography mockup
# ──────────────────────────────────────────────────────────────────────────────

PREVIEW_SAMPLE = """
<html><body style="font-family:serif;font-size:14px;padding:16px">
<h3 style="font-family:sans-serif;color:#444">Citation Preview (mock)</h3>
<p style="color:#666;font-size:12px">
  A full rendering engine is not included. Below is a structural summary
  of the CSL style loaded.
</p>
{body}
</body></html>
"""


class PreviewPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.html = wx.html.HtmlWindow(self)
        sizer.Add(self.html, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self.show_placeholder()

    def show_placeholder(self):
        self.html.SetPage(PREVIEW_SAMPLE.format(body="<p><i>No style loaded.</i></p>"))

    def update_from_root(self, root):
        if root is None:
            self.show_placeholder()
            return

        lines = []
        tag = local_tag(root)

        # Gather info
        info_el = root.find(f"{{{CSL_NS}}}info") or root.find("info")
        title_val = "(untitled)"
        if info_el is not None:
            t = info_el.find(f"{{{CSL_NS}}}title") or info_el.find("title")
            if t is not None and t.text:
                title_val = t.text.strip()

        cls = root.get("class", "")
        ver = root.get("version", "")
        locale = root.get("default-locale", "")

        lines.append(f"<h2 style='color:#333'>{title_val}</h2>")
        lines.append(f"<table style='font-size:13px;border-collapse:collapse'>")
        for k, v in [("class", cls), ("version", ver), ("locale", locale)]:
            if v:
                lines.append(f"<tr><td style='padding:2px 12px 2px 0;"
                             f"color:#888;font-family:sans-serif'>{k}</td>"
                             f"<td><b>{v}</b></td></tr>")
        lines.append("</table><br>")

        # Macros
        ns = CSL_NS
        macros = root.findall(f"{{{ns}}}macro") or root.findall("macro")
        if macros:
            lines.append("<b style='font-family:sans-serif'>Macros:</b><ul>")
            for m in macros:
                lines.append(f"<li><code>{m.get('name','?')}</code></li>")
            lines.append("</ul>")

        # Citation / bibliography
        for section in ["citation", "bibliography"]:
            el = root.find(f"{{{ns}}}{section}") or root.find(section)
            if el is not None:
                lines.append(f"<b style='font-family:sans-serif'>"
                             f"{section.capitalize()}:</b> defined<br>")

        body = "\n".join(lines)
        self.html.SetPage(PREVIEW_SAMPLE.format(body=body))


# ──────────────────────────────────────────────────────────────────────────────
# CSLTreePanel – wx.TreeCtrl showing XML element hierarchy
# ──────────────────────────────────────────────────────────────────────────────

class CSLTreePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._root_elem = None
        self._select_callback = None

        # Image list (one bitmap per known tag)
        self._il = wx.ImageList(16, 16)
        self._tag_img = {}  # tag → image index
        for tag in list(ELEMENT_ATTRS.keys()) + ["_default"]:
            bmp = make_tag_bitmap(tag if tag != "_default" else "")
            self._tag_img[tag] = self._il.Add(bmp)

        sizer = wx.BoxSizer(wx.VERTICAL)

        # Toolbar above tree
        tb = wx.ToolBar(self, style=wx.TB_FLAT | wx.TB_NODIVIDER | wx.TB_HORIZONTAL)
        self.add_btn    = tb.AddTool(wx.ID_ADD,    "Add",    wx.ArtProvider.GetBitmap(wx.ART_PLUS,   wx.ART_TOOLBAR, (16,16)), shortHelp="Add child element")
        self.del_btn    = tb.AddTool(wx.ID_DELETE, "Delete", wx.ArtProvider.GetBitmap(wx.ART_MINUS,  wx.ART_TOOLBAR, (16,16)), shortHelp="Delete selected element")
        tb.AddSeparator()
        self.up_btn     = tb.AddTool(wx.ID_UP,     "Up",     wx.ArtProvider.GetBitmap(wx.ART_GO_UP,   wx.ART_TOOLBAR, (16,16)), shortHelp="Move element up")
        self.down_btn   = tb.AddTool(wx.ID_DOWN,   "Down",   wx.ArtProvider.GetBitmap(wx.ART_GO_DOWN, wx.ART_TOOLBAR, (16,16)), shortHelp="Move element down")
        tb.AddSeparator()
        self.dup_btn    = tb.AddTool(wx.ID_DUPLICATE, "Dup", wx.ArtProvider.GetBitmap(wx.ART_COPY,  wx.ART_TOOLBAR, (16,16)), shortHelp="Duplicate element")
        tb.Realize()

        self.Bind(wx.EVT_TOOL, self._on_add,       self.add_btn)
        self.Bind(wx.EVT_TOOL, self._on_delete,    self.del_btn)
        self.Bind(wx.EVT_TOOL, self._on_move_up,   self.up_btn)
        self.Bind(wx.EVT_TOOL, self._on_move_down, self.down_btn)
        self.Bind(wx.EVT_TOOL, self._on_duplicate, self.dup_btn)

        sizer.Add(tb, 0, wx.EXPAND)

        self.tree = wx.TreeCtrl(self,
                                style=wx.TR_DEFAULT_STYLE |
                                      wx.TR_FULL_ROW_HIGHLIGHT |
                                      wx.TR_LINES_AT_ROOT)
        self.tree.AssignImageList(self._il)
        self.tree.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_sel_changed)
        sizer.Add(self.tree, 1, wx.EXPAND)

        self.SetSizer(sizer)
        # Map tree ItemId → ET.Element
        self._id_to_elem = {}

    def set_select_callback(self, cb):
        self._select_callback = cb

    def _img_for(self, tag):
        if tag in self._tag_img:
            return self._tag_img[tag]
        return self._tag_img.get("_default", 0)

    def _label_for(self, elem):
        tag = local_tag(elem)
        attrs = []
        for key in ("name", "variable", "macro", "value", "term", "href",
                    "citation-format", "class"):
            val = elem.get(key)
            if val:
                attrs.append(f'{key}="{val}"')
                break  # show only the most relevant attribute
        suffix = f"  [{attrs[0]}]" if attrs else ""
        # Add text preview for leaf text nodes
        if not list(elem) and elem.text and elem.text.strip():
            txt = elem.text.strip()[:30]
            suffix = f"  \"{txt}\""
        return f"<{tag}>{suffix}"

    def load_tree(self, root_elem):
        self._root_elem = root_elem
        self._id_to_elem = {}
        self.tree.DeleteAllItems()
        if root_elem is None:
            return
        root_id = self.tree.AddRoot(self._label_for(root_elem),
                                    image=self._img_for(local_tag(root_elem)))
        self._id_to_elem[root_id] = root_elem
        self._populate(root_id, root_elem)
        self.tree.ExpandAll()
        self.tree.SelectItem(root_id)

    def _populate(self, parent_id, parent_elem):
        for child in parent_elem:
            tag = local_tag(child)
            child_id = self.tree.AppendItem(parent_id, self._label_for(child),
                                            image=self._img_for(tag))
            self._id_to_elem[child_id] = child
            self._populate(child_id, child)

    def refresh_item(self, item_id):
        elem = self._id_to_elem.get(item_id)
        if elem is not None:
            self.tree.SetItemText(item_id, self._label_for(elem))

    def get_selected_elem(self):
        item = self.tree.GetSelection()
        if not item.IsOk():
            return None, None
        return item, self._id_to_elem.get(item)

    def get_parent_elem(self, item_id):
        parent_id = self.tree.GetItemParent(item_id)
        if not parent_id.IsOk():
            return None, None
        return parent_id, self._id_to_elem.get(parent_id)

    # ── toolbar handlers ────────────────────────────────────────────────────

    def _on_sel_changed(self, event):
        item = event.GetItem()
        elem = self._id_to_elem.get(item)
        if self._select_callback and elem is not None:
            self._select_callback(elem)

    def _on_add(self, event):
        item, elem = self.get_selected_elem()
        if elem is None:
            return
        tag = local_tag(elem)
        allowed = ELEMENT_CHILDREN.get(tag, [])
        if not allowed:
            wx.MessageBox(f"<{tag}> cannot have children.", "Add Element",
                          wx.OK | wx.ICON_INFORMATION)
            return
        dlg = AddElementDialog(self, allowed)
        if dlg.ShowModal() == wx.ID_OK and dlg.get_choice():
            new_tag = dlg.get_choice()
            ns_tag = f"{{{CSL_NS}}}{new_tag}" if CSL_NS else new_tag
            new_elem = ET.SubElement(elem, ns_tag)
            new_id = self.tree.AppendItem(item, self._label_for(new_elem),
                                          image=self._img_for(new_tag))
            self._id_to_elem[new_id] = new_elem
            self.tree.Expand(item)
            self.tree.SelectItem(new_id)
            if self._select_callback:
                self._select_callback(new_elem)
        dlg.Destroy()

    def _on_delete(self, event):
        item, elem = self.get_selected_elem()
        if elem is None or item == self.tree.GetRootItem():
            wx.MessageBox("Cannot delete the root element.", "Delete",
                          wx.OK | wx.ICON_WARNING)
            return
        parent_id, parent_elem = self.get_parent_elem(item)
        if parent_elem is None:
            return
        if wx.MessageBox(f"Delete <{local_tag(elem)}> and all its children?",
                         "Confirm Delete", wx.YES_NO | wx.ICON_WARNING) != wx.YES:
            return
        parent_elem.remove(elem)
        del self._id_to_elem[item]
        self.tree.Delete(item)
        # Select parent
        if parent_id.IsOk():
            self.tree.SelectItem(parent_id)
            if self._select_callback:
                self._select_callback(self._id_to_elem.get(parent_id))

    def _on_move_up(self, event):
        self._move(-1)

    def _on_move_down(self, event):
        self._move(1)

    def _move(self, direction):
        item, elem = self.get_selected_elem()
        if elem is None or item == self.tree.GetRootItem():
            return
        parent_id, parent_elem = self.get_parent_elem(item)
        if parent_elem is None:
            return
        children = list(parent_elem)
        idx = children.index(elem)
        new_idx = idx + direction
        if not (0 <= new_idx < len(children)):
            return
        # Swap in XML
        parent_elem.remove(elem)
        parent_elem.insert(new_idx, elem)
        # Rebuild tree under parent
        self._rebuild_subtree(parent_id, parent_elem)
        # Re-select
        count = self.tree.GetChildrenCount(parent_id, False)
        child_id, cookie = self.tree.GetFirstChild(parent_id)
        for _ in range(new_idx):
            child_id, cookie = self.tree.GetNextChild(parent_id, cookie)
        if child_id.IsOk():
            self.tree.SelectItem(child_id)

    def _rebuild_subtree(self, parent_id, parent_elem):
        """Delete and re-add all children of parent_id from parent_elem."""
        child_id, cookie = self.tree.GetFirstChild(parent_id)
        while child_id.IsOk():
            next_id, cookie = self.tree.GetNextChild(parent_id, cookie)
            self._remove_id_recursive(child_id)
            self.tree.Delete(child_id)
            child_id = next_id
        self._populate(parent_id, parent_elem)
        self.tree.Expand(parent_id)

    def _remove_id_recursive(self, item_id):
        if item_id in self._id_to_elem:
            del self._id_to_elem[item_id]
        child, cookie = self.tree.GetFirstChild(item_id)
        while child.IsOk():
            self._remove_id_recursive(child)
            child, cookie = self.tree.GetNextChild(item_id, cookie)

    def _on_duplicate(self, event):
        item, elem = self.get_selected_elem()
        if elem is None or item == self.tree.GetRootItem():
            return
        parent_id, parent_elem = self.get_parent_elem(item)
        if parent_elem is None:
            return
        dup = copy.deepcopy(elem)
        children = list(parent_elem)
        idx = children.index(elem)
        parent_elem.insert(idx + 1, dup)
        self._rebuild_subtree(parent_id, parent_elem)


# ──────────────────────────────────────────────────────────────────────────────
# Main Frame
# ──────────────────────────────────────────────────────────────────────────────

class CSLEditorFrame(wx.Frame):
    APP_NAME = "Visual CSL Editor"

    def __init__(self):
        super().__init__(None, title=self.APP_NAME,
                         size=(1200, 750),
                         style=wx.DEFAULT_FRAME_STYLE)

        self._filepath = None
        self._root_elem = None
        self._modified = False

        self._build_menu()
        self._build_toolbar()
        self._build_ui()
        self._build_statusbar()

        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Centre()

        # Start with blank style
        self._load_from_string(BLANK_CSL, "<new>")

    # ── layout ─────────────────────────────────────────────────────────────

    def _build_menu(self):
        mb = wx.MenuBar()

        # File
        file_menu = wx.Menu()
        self._mi_new   = file_menu.Append(wx.ID_NEW,   "&New\tCtrl+N")
        self._mi_open  = file_menu.Append(wx.ID_OPEN,  "&Open…\tCtrl+O")
        file_menu.AppendSeparator()
        self._mi_save  = file_menu.Append(wx.ID_SAVE,  "&Save\tCtrl+S")
        self._mi_saveas= file_menu.Append(wx.ID_SAVEAS, "Save &As…\tCtrl+Shift+S")
        file_menu.AppendSeparator()
        self._mi_quit  = file_menu.Append(wx.ID_EXIT,  "&Quit\tCtrl+Q")
        mb.Append(file_menu, "&File")

        # Edit
        edit_menu = wx.Menu()
        self._mi_copy_xml = edit_menu.Append(wx.ID_COPY, "&Copy XML\tCtrl+C")
        self._mi_validate = edit_menu.Append(wx.ID_ANY, "&Validate Structure\tF5")
        mb.Append(edit_menu, "&Edit")

        # View
        view_menu = wx.Menu()
        self._mi_expand = view_menu.Append(wx.ID_ANY, "&Expand All")
        self._mi_collapse = view_menu.Append(wx.ID_ANY, "C&ollapse All")
        mb.Append(view_menu, "&View")

        # Help
        help_menu = wx.Menu()
        help_menu.Append(wx.ID_ABOUT, "&About")
        mb.Append(help_menu, "&Help")

        self.SetMenuBar(mb)

        self.Bind(wx.EVT_MENU, self._on_new,        self._mi_new)
        self.Bind(wx.EVT_MENU, self._on_open,       self._mi_open)
        self.Bind(wx.EVT_MENU, self._on_save,       self._mi_save)
        self.Bind(wx.EVT_MENU, self._on_save_as,    self._mi_saveas)
        self.Bind(wx.EVT_MENU, self._on_quit,       self._mi_quit)
        self.Bind(wx.EVT_MENU, self._on_copy_xml,   self._mi_copy_xml)
        self.Bind(wx.EVT_MENU, self._on_validate,   self._mi_validate)
        self.Bind(wx.EVT_MENU, self._on_expand_all, self._mi_expand)
        self.Bind(wx.EVT_MENU, self._on_collapse_all, self._mi_collapse)
        self.Bind(wx.EVT_MENU, self._on_about,      id=wx.ID_ABOUT)

    def _build_toolbar(self):
        tb = self.CreateToolBar(wx.TB_FLAT | wx.TB_NODIVIDER | wx.TB_HORIZONTAL)
        tb.AddTool(wx.ID_NEW,  "New",  wx.ArtProvider.GetBitmap(wx.ART_NEW,     wx.ART_TOOLBAR), shortHelp="New style")
        tb.AddTool(wx.ID_OPEN, "Open", wx.ArtProvider.GetBitmap(wx.ART_FILE_OPEN,wx.ART_TOOLBAR), shortHelp="Open CSL file")
        tb.AddTool(wx.ID_SAVE, "Save", wx.ArtProvider.GetBitmap(wx.ART_FILE_SAVE,wx.ART_TOOLBAR), shortHelp="Save CSL file")
        tb.AddSeparator()
        tb.Realize()
        self.Bind(wx.EVT_TOOL, self._on_new,  id=wx.ID_NEW)
        self.Bind(wx.EVT_TOOL, self._on_open, id=wx.ID_OPEN)
        self.Bind(wx.EVT_TOOL, self._on_save, id=wx.ID_SAVE)

    def _build_statusbar(self):
        self.sb = self.CreateStatusBar(3)
        self.sb.SetStatusWidths([-3, -1, -1])
        self.sb.SetStatusText("Ready", 0)
        self.sb.SetStatusText("", 1)
        self.sb.SetStatusText("", 2)

    def _build_ui(self):
        """Build the AUI-managed layout."""
        self._aui = wx.aui.AuiManager(self)

        # Left: CSL tree
        self.tree_panel = CSLTreePanel(self)
        self.tree_panel.set_select_callback(self._on_elem_selected)

        # Right: properties
        self.props_panel = PropertiesPanel(self)
        self.props_panel.set_change_callback(self._on_props_changed)

        # Bottom-left: XML source / preview in a notebook
        self.bottom_nb = wx.Notebook(self)
        self.xml_panel = XMLSourcePanel(self.bottom_nb)
        self.xml_panel.set_change_callback(self._on_xml_applied)
        self.preview_panel = PreviewPanel(self.bottom_nb)
        self.bottom_nb.AddPage(self.xml_panel,     "XML Source")
        self.bottom_nb.AddPage(self.preview_panel, "Style Preview")
        self.bottom_nb.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._on_nb_page_changed)

        self._aui.AddPane(self.tree_panel,
                          wx.aui.AuiPaneInfo()
                          .Name("tree").Caption("CSL Structure")
                          .Left().Layer(1).Position(0)
                          .BestSize(320, 500).MinSize(200, 200)
                          .CloseButton(False).Floatable(False))

        self._aui.AddPane(self.props_panel,
                          wx.aui.AuiPaneInfo()
                          .Name("props").Caption("Properties")
                          .Right().Layer(1).Position(0)
                          .BestSize(320, 500).MinSize(220, 200)
                          .CloseButton(False).Floatable(False))

        self._aui.AddPane(self.bottom_nb,
                          wx.aui.AuiPaneInfo()
                          .Name("bottom").Caption("Source / Preview")
                          .Center().Layer(0)
                          .BestSize(600, 300).MinSize(300, 150)
                          .CloseButton(False).Floatable(False))

        self._aui.Update()

    # ── document helpers ────────────────────────────────────────────────────

    def _load_from_string(self, xml_str, filepath):
        try:
            root = parse_csl(xml_str)
        except ET.ParseError as e:
            wx.MessageBox(f"XML parse error:\n{e}", "Error",
                          wx.OK | wx.ICON_ERROR)
            return False
        self._root_elem = root
        self._filepath = filepath
        self._modified = False
        self._refresh_all(xml_str)
        self._update_title()
        return True

    def _refresh_all(self, xml_str=None):
        self.tree_panel.load_tree(self._root_elem)
        self.props_panel.clear()
        if xml_str is None:
            xml_str = elem_to_str(self._root_elem)
        self.xml_panel.set_xml(xml_str)
        self.preview_panel.update_from_root(self._root_elem)

    def _update_title(self):
        name = os.path.basename(self._filepath) if self._filepath else "Untitled"
        mod = " *" if self._modified else ""
        self.SetTitle(f"{self.APP_NAME} – {name}{mod}")

    def _mark_modified(self):
        self._modified = True
        self._update_title()

    def _ask_save_changes(self):
        """Ask user to save. Returns False if user cancelled."""
        if not self._modified:
            return True
        res = wx.MessageBox("Save changes before closing?",
                            "Unsaved changes",
                            wx.YES_NO | wx.CANCEL | wx.ICON_WARNING)
        if res == wx.YES:
            return self._do_save()
        if res == wx.NO:
            return True
        return False  # CANCEL

    def _do_save(self):
        if not self._filepath or self._filepath == "<new>":
            return self._do_save_as()
        return self._write_file(self._filepath)

    def _do_save_as(self):
        with wx.FileDialog(self, "Save CSL file",
                           wildcard="CSL files (*.csl)|*.csl|All files (*.*)|*.*",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return False
            path = dlg.GetPath()
        return self._write_file(path)

    def _write_file(self, path):
        try:
            xml_str = elem_to_str(self._root_elem)
            with open(path, "w", encoding="utf-8") as f:
                f.write(xml_str)
            self._filepath = path
            self._modified = False
            self._update_title()
            self.sb.SetStatusText(f"Saved: {path}", 0)
            return True
        except OSError as e:
            wx.MessageBox(f"Could not save file:\n{e}", "Error",
                          wx.OK | wx.ICON_ERROR)
            return False

    # ── event: element selected in tree ────────────────────────────────────

    def _on_elem_selected(self, elem):
        self.props_panel.load_element(elem)
        tag = local_tag(elem)
        self.sb.SetStatusText(f"Selected: <{tag}>", 1)
        attribs = ", ".join(f'{k}="{v}"' for k, v in list(elem.attrib.items())[:3])
        self.sb.SetStatusText(attribs, 2)

    # ── event: properties panel changed ─────────────────────────────────────

    def _on_props_changed(self):
        # Refresh tree label for selected item
        item, _ = self.tree_panel.get_selected_elem()
        if item and item.IsOk():
            self.tree_panel.refresh_item(item)
        # Update XML source pane lazily
        self.xml_panel.set_xml(elem_to_str(self._root_elem))
        self._mark_modified()

    # ── event: XML source applied ────────────────────────────────────────────

    def _on_xml_applied(self, xml_str):
        try:
            root = parse_csl(xml_str)
        except ET.ParseError as e:
            wx.MessageBox(f"XML parse error:\n{e}", "Error", wx.OK | wx.ICON_ERROR)
            return
        self._root_elem = root
        self.tree_panel.load_tree(root)
        self.props_panel.clear()
        self.preview_panel.update_from_root(root)
        self._mark_modified()

    # ── event: notebook page changed ─────────────────────────────────────────

    def _on_nb_page_changed(self, event):
        page = event.GetSelection()
        if page == 1:  # Preview tab
            self.preview_panel.update_from_root(self._root_elem)

    # ── menu handlers ────────────────────────────────────────────────────────

    def _on_new(self, event):
        if not self._ask_save_changes():
            return
        self._load_from_string(BLANK_CSL, "<new>")

    def _on_open(self, event):
        if not self._ask_save_changes():
            return
        with wx.FileDialog(self, "Open CSL file",
                           wildcard="CSL files (*.csl)|*.csl|All files (*.*)|*.*",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()
        try:
            with open(path, "r", encoding="utf-8") as f:
                xml_str = f.read()
        except OSError as e:
            wx.MessageBox(f"Could not open file:\n{e}", "Error",
                          wx.OK | wx.ICON_ERROR)
            return
        self._load_from_string(xml_str, path)
        self.sb.SetStatusText(f"Opened: {path}", 0)

    def _on_save(self, event):
        self._do_save()

    def _on_save_as(self, event):
        self._do_save_as()

    def _on_quit(self, event):
        self.Close()

    def _on_close(self, event):
        if self._ask_save_changes():
            self._aui.UnInit()
            event.Skip()
        # else do nothing (user cancelled)

    def _on_copy_xml(self, event):
        xml_str = elem_to_str(self._root_elem)
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(xml_str))
            wx.TheClipboard.Close()
        self.sb.SetStatusText("XML copied to clipboard", 0)

    def _on_validate(self, event):
        if self._root_elem is None:
            return
        errors = []
        self._validate_elem(self._root_elem, errors)
        if errors:
            msg = "Validation issues:\n\n" + "\n".join(f"• {e}" for e in errors[:20])
            wx.MessageBox(msg, "Validation Results", wx.OK | wx.ICON_WARNING)
        else:
            wx.MessageBox("No structural issues found.", "Validation OK",
                          wx.OK | wx.ICON_INFORMATION)

    def _validate_elem(self, elem, errors, depth=0):
        tag = local_tag(elem)
        allowed_children = set(ELEMENT_CHILDREN.get(tag, []))
        for child in elem:
            child_tag = local_tag(child)
            if allowed_children and child_tag not in allowed_children:
                errors.append(f"<{child_tag}> is not a valid child of <{tag}>")
            self._validate_elem(child, errors, depth + 1)

    def _on_expand_all(self, event):
        self.tree_panel.tree.ExpandAll()

    def _on_collapse_all(self, event):
        root = self.tree_panel.tree.GetRootItem()
        if root.IsOk():
            self.tree_panel.tree.CollapseAllChildren(root)
            self.tree_panel.tree.Expand(root)

    def _on_about(self, event):
        info = wx.adv.AboutDialogInfo() if hasattr(wx, "adv") else None
        msg = (
            "Visual CSL Editor\n\n"
            "A graphical editor for Citation Style Language (.csl) files.\n\n"
            "CSL is used by Zotero, Mendeley, and other reference managers\n"
            "to define citation and bibliography formatting.\n\n"
            "Built with Python + wxWidgets."
        )
        wx.MessageBox(msg, f"About {self.APP_NAME}", wx.OK | wx.ICON_INFORMATION)


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    app = wx.App(False)
    frame = CSLEditorFrame()
    frame.Show()

    # If a file path was passed on the command line, open it
    if len(sys.argv) > 1:
        path = sys.argv[1]
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    xml_str = f.read()
                frame._load_from_string(xml_str, path)
            except OSError as e:
                wx.MessageBox(f"Could not open file:\n{e}", "Error",
                              wx.OK | wx.ICON_ERROR)

    app.MainLoop()


if __name__ == "__main__":
    main()
