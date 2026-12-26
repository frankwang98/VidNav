// Temporary diagnostic Worker. Only requests the two fixed search origins.
function extract(site, page) {
  const videos = new Map()
  const yt = site === 'youtube'
  const blocks = page.split(yt ? '"videoRenderer":' : 'class="bili-video-card__wrap"')
  for (const block of blocks.slice(1)) {
    const id = yt ? block.match(/"videoId"\s*:\s*"([\w-]{11})"/)?.[1]
      : block.match(/href="\/\/www\.bilibili\.com\/video\/(BV\w{10})\//)?.[1]
    if (!id || videos.has(id)) continue
    let title, cover
    if (yt) {
      const raw = block.match(/"title":\s*\{"runs":\s*\[\{"text":\s*("(?:[^"\\]|\\.)*")/)?.[1]
      if (raw) title = JSON.parse(raw)
      cover = 'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg'
    } else {
      const image = block.match(/<img src="(\/\/[\w.-]+\.hdslb\.com\/[^"@]+)[^"]*" alt="([^"]+)"/)
      if (image) {
        title = image[2]
        cover = 'https:' + image[1]
      }
    }
    if (title) videos.set(id, {id, title, cover})
    if (videos.size === 10) break
  }
  return [...videos.values()]
}

async function inspect(site, url) {
  const start = Date.now()
  try {
    const response = await fetch(url, {
      signal: AbortSignal.timeout(9000),
      headers: {'Accept-Language':'zh-CN,zh;q=0.9,en;q=0.8'}
    })
    const page = await response.text()
    const items = extract(site, page)
    return {site, status:response.status, ms:Date.now()-start, items,
      pageTitle:page.match(/<title[^>]*>(.*?)<\/title>/i)?.[1]?.slice(0,100)}
  } catch (error) {
    return {site, error:error.name, ms:Date.now()-start, items:[]}
  }
}

export default {
  async fetch(request) {
    const query = new URL(request.url).searchParams.get('q')?.trim()
    if (!query || query.length > 120) return new Response('Invalid query', {status:400})
    const term = encodeURIComponent(query)
    const results = await Promise.all([
      inspect('youtube', 'https://www.youtube.com/results?search_query=' + term),
      inspect('bilibili', 'https://search.bilibili.com/all?keyword=' + term)
    ])
    return Response.json({colo:request.cf?.colo,results}, {headers:{
      'Access-Control-Allow-Origin':'*','Cache-Control':'no-store'
    }})
  }
}
