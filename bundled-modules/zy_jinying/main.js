"use strict";

var SOURCE_NAME = "金鹰点播";
var API_BASE = "https://jyzyapi.com/provide/vod/from/jinyingyun/at/json";
var SITE_ORIGIN = "https://jyzyapi.com/";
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
