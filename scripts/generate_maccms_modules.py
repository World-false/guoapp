#!/usr/bin/env python3
"""Generate guoapp v1 JS modules for non-adult MacCMS v10 JSON video sources."""

from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BUNDLED_MODULES_DIR = ROOT / "bundled-modules"

OFFICIAL_MODULE_IDS = frozenset({
    "beabox",
    "chaoliu",
    "dsd",
    "guipian",
    "hanime1",
    "hanxiaoquan",
    "heitao",
    "hongguo",
    "huangdou",
    "huangguo-old",
    "huangguo-video",
    "huangguoai",
    "huangju",
    "ikanbot",
    "jinguoduanju",
    "missav",
    "sorani",
    "yeguo",
})


@dataclass(frozen=True)
class MacCMSSource:
    id: str
    name: str
    api: str
    description: str
    extra_hosts: tuple[str, ...] = ()
    supports_search: bool = True


# Curated list of distinct non-adult (adult: false) MacCMS v10 JSON sources
# covering movies, TV dramas, anime, variety shows, and short dramas.
CANDIDATE_SOURCES: tuple[MacCMSSource, ...] = (
    MacCMSSource("zy_360", "360资源", "https://360zyzz.com/api.php/provide/vod", "360影视动漫综合资源站"),
    MacCMSSource("zy_changzhang", "厂长资源", "https://api.changzhang.tv/api.php/provide/vod", "厂长高清影视动漫资源站"),
    MacCMSSource("zy_dazhong", "大众资源", "https://cdn.dzzyapi.com/api.php/provide/vod", "大众高清影视动漫资源站"),
    MacCMSSource("zy_hongniu", "红牛资源", "https://www.hongniuzy2.com/api.php/provide/vod", "红牛影视动漫综合资源站"),
    MacCMSSource("zy_ikun", "iKun资源", "https://ikunzyapi.com/api.php/provide/vod", "iKun影视动漫综合资源站"),
    MacCMSSource("zy_iqiyi", "爱奇艺资源", "https://iqiyizyapi.com/api.php/provide/vod", "爱奇艺影视动漫综合资源站"),
    MacCMSSource("zy_jinying", "金鹰点播", "https://jyzyapi.com/provide/vod/from/jinyingyun/at/json", "金鹰点播影视动漫资源站"),
    MacCMSSource("zy_maoyan", "猫眼资源", "https://api.maoyanapi.top/api.php/provide/vod", "猫眼影视动漫综合资源站"),
    MacCMSSource("zy_modu", "魔都资源", "https://www.mdzyapi.com/api.php/provide/vod", "魔都影视动漫综合资源站"),
    MacCMSSource("zy_muji", "母鸡资源", "https://mujiziyuan00.com/api.php/provide/vod", "母鸡高清影视动漫资源站"),
    MacCMSSource("zy_paomo", "泡沫资源", "https://api.pmzy.tv/api.php/provide/vod", "泡沫高清影视动漫资源站"),
    MacCMSSource("zy_ruyi", "如意资源", "https://cj.rycjapi.com/api.php/provide/vod", "如意影视动漫综合资源站"),
)

MAIN_JS_TEMPLATE = r'''"use strict";

var SOURCE_NAME = __SOURCE_NAME__;
var API_BASE = __API_BASE__;
var SITE_ORIGIN = __SITE_ORIGIN__;
var CATEGORY_CACHE_TTL_MS = 10 * 60 * 1000;

var BLOCKED_ADULT_PATTERN = /(福利|伦理|理论|三级|写真|成人|里番|情色|色情|午夜|无码|有码|女优|18\+|限制级|激情|诱惑|偷拍|自拍|国产自拍|中文字幕|动漫里番|韩国伦理|香港伦理|日本伦理|台湾伦理|西洋伦理|港台三级|日本三级|韩国三级|欧美三级|\bAV\b)/i;

function isBlockedAdultText(text) {
  return BLOCKED_ADULT_PATTERN.test(String(text || ""));
}

function buildApiUrl(params) {
  var sep = API_BASE.indexOf("?") >= 0 ? "&" : "?";
  var parts = [];
  for (var key in params) {
    if (!Object.prototype.hasOwnProperty.call(params, key)) continue;
    var val = params[key];
    if (val === undefined || val === null || val === "") continue;
    parts.push(encodeURIComponent(key) + "=" + encodeURIComponent(String(val)));
  }
  return parts.length ? API_BASE + sep + parts.join("&") : API_BASE;
}

function fetchJson(params) {
  var url = buildApiUrl(params);
  var resp = host.fetchText({
    url: url,
    referer: SITE_ORIGIN,
    noCache: false,
  });
  var body = String((resp && resp.body) || "").replace(/^\uFEFF/, "").trim();
  if (!body) {
    throw new Error(SOURCE_NAME + "返回空响应");
  }
  var parsed;
  try {
    parsed = JSON.parse(host.preserveIntegers(body));
  } catch (err) {
    throw new Error(SOURCE_NAME + "接口返回非 JSON 内容");
  }
  if (!parsed || typeof parsed !== "object") {
    throw new Error(SOURCE_NAME + "接口响应格式无效");
  }
  return parsed;
}

function cleanText(raw) {
  return String(raw || "")
    .replace(/\r\n|\r|\n/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function stripHtml(raw) {
  return cleanText(
    String(raw || "")
      .replace(/<[^>]+>/g, " ")
      .replace(/&nbsp;/gi, " ")
      .replace(/&amp;/gi, "&")
      .replace(/&lt;/gi, "<")
      .replace(/&gt;/gi, ">")
      .replace(/&quot;/gi, '"')
      .replace(/&#39;/gi, "'")
  );
}

function normalizeUrl(raw) {
  var url = String(raw || "").trim();
  if (!url) return "";
  if (url.indexOf("//") === 0) return "https:" + url;
  if (/^https?:\/\//i.test(url)) return url;
  return "";
}

function parseEpisodeCount(item) {
  var total = Number(item.vod_total || 0);
  if (total > 0 && isFinite(total)) return Math.floor(total);
  var remarks = String(item.vod_remarks || "");
  var m = remarks.match(/(\d+)\s*集/);
  if (m) return Number(m[1]) || 0;
  var playUrl = String(item.vod_play_url || "");
  if (playUrl) {
    var groups = playUrl.split("$$$");
    var maxLen = 0;
    for (var i = 0; i < groups.length; i++) {
      var eps = groups[i].split("#").filter(function (x) { return x.trim() !== ""; });
      if (eps.length > maxLen) maxLen = eps.length;
    }
    if (maxLen > 0) return maxLen;
  }
  return 0;
}

function loadBlockedCategoryIds() {
  var cached = host.cacheGet("blocked_category_ids");
  if (!cached) return {};
  try {
    var obj = JSON.parse(cached);
    return obj && typeof obj === "object" ? obj : {};
  } catch (err) {
    return {};
  }
}

function loadCategoryCache() {
  var cached = host.cacheGet("categories");
  if (!cached) return null;
  try {
    var list = JSON.parse(cached);
    return Array.isArray(list) ? list : null;
  } catch (err) {
    return null;
  }
}

function isBlockedItem(item, blockedIds) {
  if (!item || typeof item !== "object") return true;
  var tid = String(item.type_id || "").trim();
  if (tid && blockedIds[tid]) return true;
  if (isBlockedAdultText(item.type_name)) return true;
  if (isBlockedAdultText(item.vod_class)) return true;
  return false;
}

function mapDrama(item) {
  var sourceId = String(item.vod_id || "").trim();
  var title = cleanText(item.vod_name || "");
  var desc = stripHtml(item.vod_blurb || item.vod_content || "");
  var cover = normalizeUrl(item.vod_pic || "");
  var remark = cleanText(item.vod_remarks || "");
  var typeName = cleanText(item.type_name || "");
  var score = cleanText(item.vod_douban_score || item.vod_score || "");
  var year = cleanText(item.vod_year || "");
  var area = cleanText(item.vod_area || "");
  var tags = [];
  if (year && year !== "0") tags.push(year);
  if (area) tags.push(area);
  if (item.vod_class) {
    var parts = String(item.vod_class).split(/[,，/\s]+/);
    for (var i = 0; i < parts.length; i++) {
      var tag = parts[i].trim();
      if (tag && tags.indexOf(tag) === -1 && tags.length < 5) {
        tags.push(tag);
      }
    }
  }
  return {
    id: host.dramaId(sourceId),
    source: host.source,
    sourceId: sourceId,
    title: title,
    name: title,
    desc: desc,
    intro: desc,
    cover: cover,
    totalEpisode: parseEpisodeCount(item),
    category: typeName,
    categoryName: typeName,
    typeName: typeName,
    remark: remark,
    badge: remark,
    score: score,
    onlineDate: cleanText(item.vod_time || ""),
    tags: tags,
  };
}

function parsePlayLines(item) {
  var rawFrom = String(item.vod_play_from || "");
  var rawUrl = String(item.vod_play_url || "");
  if (!rawUrl.trim()) return [];
  var fromGroups = rawFrom ? rawFrom.split("$$$") : [];
  var urlGroups = rawUrl.split("$$$");
  var lines = [];

  for (var i = 0; i < urlGroups.length; i++) {
    var fromName = cleanText(fromGroups[i] || "").toLowerCase();
    var entries = urlGroups[i].split("#");
    var episodes = [];
    var m3u8Count = 0;
    var directMediaCount = 0;

    for (var j = 0; j < entries.length; j++) {
      var entry = entries[j].trim();
      if (!entry) continue;
      var epTitle = "";
      var epUrl = "";
      var dollar = entry.indexOf("$");
      if (dollar >= 0) {
        epTitle = cleanText(entry.slice(0, dollar));
        epUrl = normalizeUrl(entry.slice(dollar + 1));
      } else {
        epUrl = normalizeUrl(entry);
      }
      if (!epUrl) continue;
      var lowerUrl = epUrl.toLowerCase();
      var pathOnly = lowerUrl.split("?")[0].split("#")[0];
      var isM3u8 = pathOnly.slice(-5) === ".m3u8" || lowerUrl.indexOf(".m3u8") >= 0;
      var isDirect = isM3u8 || /\.(mp4|mkv|flv|webm|ts)$/.test(pathOnly);
      if (isM3u8) m3u8Count++;
      if (isDirect) directMediaCount++;
      episodes.push({
        title: epTitle || ("第 " + (episodes.length + 1) + " 集"),
        url: epUrl,
        isM3u8: isM3u8,
        isDirect: isDirect,
      });
    }

    if (episodes.length === 0) continue;
    var score = 0;
    if (m3u8Count > 0) score += 1000;
    else if (directMediaCount > 0) score += 500;
    if (fromName.indexOf("m3u8") >= 0) score += 200;
    score += Math.min(episodes.length, 500);
    lines.push({
      from: fromName,
      score: score,
      m3u8Count: m3u8Count,
      directMediaCount: directMediaCount,
      episodes: episodes,
    });
  }

  lines.sort(function (a, b) {
    return b.score - a.score;
  });
  return lines;
}

var NON_VIDEO_CATEGORY_PATTERN = /(文章|公告|资讯|新闻|专题|明星|演员)/i;

function categories(force) {
  if (!force) {
    var cached = loadCategoryCache();
    if (cached && cached.length > 0) {
      return cached;
    }
  }
  var data = fetchJson({ ac: "list" });
  var rawList = Array.isArray(data.class) ? data.class : [];
  var parentIds = {};
  for (var p = 0; p < rawList.length; p++) {
    var pe = rawList[p];
    if (!pe || typeof pe !== "object") continue;
    var pid = String(pe.type_pid === undefined ? "" : pe.type_pid).trim();
    if (pid && pid !== "0") {
      parentIds[pid] = true;
    }
  }
  var items = [];
  var blockedIds = {};
  var seen = {};
  for (var i = 0; i < rawList.length; i++) {
    var entry = rawList[i];
    if (!entry || typeof entry !== "object") continue;
    var id = String(entry.type_id === undefined ? "" : entry.type_id).trim();
    var name = cleanText(entry.type_name || "");
    if (!id || !name || seen[id]) continue;
    if (isBlockedAdultText(name)) {
      blockedIds[id] = true;
      continue;
    }
    if (parentIds[id] || NON_VIDEO_CATEGORY_PATTERN.test(name)) {
      continue;
    }
    seen[id] = true;
    items.push({ id: id, name: name });
  }
  host.cacheSet("categories", JSON.stringify(items), CATEGORY_CACHE_TTL_MS);
  host.cacheSet("blocked_category_ids", JSON.stringify(blockedIds), CATEGORY_CACHE_TTL_MS);
  return items;
}

function validCategory(category) {
  var key = String(category || "").trim();
  if (key === "") return true;
  var blockedIds = loadBlockedCategoryIds();
  if (blockedIds[key]) return false;
  var cached = loadCategoryCache();
  if (cached && cached.length > 0) {
    for (var i = 0; i < cached.length; i++) {
      if (cached[i].id === key) return true;
    }
    return false;
  }
  return /^\d+$/.test(key);
}

function parseListPage(data, page) {
  var list = Array.isArray(data.list) ? data.list : [];
  var blockedIds = loadBlockedCategoryIds();
  var items = [];
  var seen = {};
  for (var i = 0; i < list.length; i++) {
    var entry = list[i];
    if (isBlockedItem(entry, blockedIds)) continue;
    var sid = String(entry.vod_id || "").trim();
    var title = cleanText(entry.vod_name || "");
    if (!sid || !title || seen[sid]) continue;
    seen[sid] = true;
    items.push(mapDrama(entry));
  }
  var pageCount = Number(data.pagecount || 0);
  var hasMore = pageCount > 0 ? page < pageCount : list.length >= 10;
  return { items: items, hasMore: hasMore };
}

function catalogPage(page, category) {
  var pg = Math.max(1, Number(page) || 1);
  var cat = String(category || "").trim();
  if (!validCategory(cat)) {
    throw new Error(SOURCE_NAME + "不支持分类 " + cat);
  }
  var params = { ac: "detail", pg: pg };
  if (cat) params.t = cat;
  var data = fetchJson(params);
  return parseListPage(data, pg);
}

function search(page, query) {
  var q = cleanText(query || "");
  if (!q) return { items: [], hasMore: false };
  var pg = Math.max(1, Number(page) || 1);
  var data;
  try {
    data = fetchJson({ ac: "detail", wd: q, pg: pg });
  } catch (err) {
    data = fetchJson({ ac: "list", wd: q, pg: pg });
  }
  return parseListPage(data, pg);
}

function detail(sourceId) {
  var sid = String(sourceId || "").trim();
  if (!sid) {
    throw new Error(SOURCE_NAME + "剧集 ID 为空");
  }
  var data = fetchJson({ ac: "detail", ids: sid });
  var list = Array.isArray(data.list) ? data.list : [];
  if (list.length === 0) {
    throw new Error(SOURCE_NAME + "未找到该剧集详情");
  }
  var item = list[0];
  var lines = parsePlayLines(item);
  var chosen = null;
  for (var i = 0; i < lines.length; i++) {
    if (lines[i].directMediaCount > 0) {
      chosen = lines[i];
      break;
    }
  }
  if (!chosen && lines.length > 0) {
    chosen = lines[0];
  }
  var chapters = [];
  if (chosen) {
    var eps = chosen.episodes;
    var directOnly = chosen.directMediaCount > 0;
    for (var j = 0; j < eps.length; j++) {
      if (directOnly && !eps[j].isDirect) continue;
      var index = chapters.length + 1;
      chapters.push({
        id: host.chapterId(sid, String(index)),
        source: host.source,
        title: eps[j].title,
        videoUrl: eps[j].url,
        currentEpisode: index,
        referer: "",
      });
    }
  }
  if (chapters.length === 0) {
    throw new Error(SOURCE_NAME + "该剧暂无可播放分集");
  }
  return {
    drama: mapDrama(item),
    chapters: chapters,
  };
}

function resolveMedia(task) {
  var chapter = task && task.chapter ? task.chapter : {};
  var url = normalizeUrl(chapter.videoUrl || chapter.pageUrl || "");
  if (!url) {
    throw new Error(SOURCE_NAME + "分集缺少播放地址");
  }
  var referer = String(chapter.referer || "");
  var creds = { omitFetchMetadata: true };
  try {
    return host.prepareWebMedia({ url: url, referer: referer, credentials: creds }, SOURCE_NAME);
  } catch (err) {
    if (referer !== SITE_ORIGIN) {
      return host.prepareWebMedia({ url: url, referer: SITE_ORIGIN, credentials: creds }, SOURCE_NAME);
    }
    throw err;
  }
}

module.exports = {
  validCategory: validCategory,
  categories: categories,
  catalogPage: catalogPage,
  search: search,
  detail: detail,
  resolveMedia: resolveMedia,
};
'''


def build_manifest(source: MacCMSSource) -> dict:
    parsed = urlparse(source.api)
    if not parsed.hostname:
        raise ValueError(f"Invalid API URL for {source.id}: {source.api}")
    if source.id in OFFICIAL_MODULE_IDS:
        raise ValueError(f"Module ID collides with official module: {source.id}")
    hosts = [parsed.hostname.lower()]
    for extra in source.extra_hosts:
        h = extra.lower().strip()
        if h and h not in hosts:
            hosts.append(h)
    return {
        "id": source.id,
        "name": source.name,
        "version": "1.0.0",
        "description": source.description,
        "runtime": "js",
        "api": 1,
        "adult": False,
        "hosts": hosts,
        "capabilities": ["search"] if source.supports_search else [],
        "allowEmptyCatalog": False,
        "noHostRotation": True,
        "skipVipPrompt": True,
    }


def build_main_js(source: MacCMSSource) -> str:
    parsed = urlparse(source.api)
    origin = f"{parsed.scheme}://{parsed.netloc}/"
    return (
        MAIN_JS_TEMPLATE
        .replace("__SOURCE_NAME__", json.dumps(source.name, ensure_ascii=False))
        .replace("__API_BASE__", json.dumps(source.api, ensure_ascii=False))
        .replace("__SITE_ORIGIN__", json.dumps(origin, ensure_ascii=False))
    )


def generate_modules(selected_ids: set[str] | None = None, clean: bool = False) -> list[Path]:
    BUNDLED_MODULES_DIR.mkdir(parents=True, exist_ok=True)
    if clean:
        for child in BUNDLED_MODULES_DIR.iterdir():
            if child.is_dir() and child.name.startswith("zy_"):
                shutil.rmtree(child)
    created: list[Path] = []
    seen_ids: set[str] = set()
    for source in CANDIDATE_SOURCES:
        if selected_ids and source.id not in selected_ids:
            continue
        if source.id in seen_ids:
            raise ValueError(f"Duplicate source ID: {source.id}")
        seen_ids.add(source.id)
        mod_dir = BUNDLED_MODULES_DIR / source.id
        mod_dir.mkdir(parents=True, exist_ok=True)
        manifest = build_manifest(source)
        (mod_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (mod_dir / "main.js").write_text(build_main_js(source), encoding="utf-8")
        created.append(mod_dir)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate MacCMS v10 JSON bundled modules for guoapp.")
    parser.add_argument("--only", help="Comma-separated module IDs to generate.")
    parser.add_argument("--clean", action="store_true", help="Remove existing zy_* directories before generating.")
    args = parser.parse_args()
    selected = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    created = generate_modules(selected_ids=selected, clean=args.clean)
    print(f"Generated {len(created)} MacCMS modules under {BUNDLED_MODULES_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
