// Read the published bibliographies so corrections to a source page also
// reach the catalogue. Page anchors remain available for citation context.
const ResearchLibrary = (() => {
  const pages = [
    [NATURAL_HISTORY_HTML, "Geology and climate"],
    [FAUNA_FLORA_HTML, "Plants and animals"],
    [CATCHMENT_HTML, "The basin"],
    [RAIN_TO_LAKE_HTML, "From rain to lake"],
    [LAKE_HTML, "The lake"], [FLOODS_HTML, "Fillings"],
    [COUNTRY_HTML, "Country and people"], [ABORIGINAL_CULTURE_HTML, "Peoples"],
    [STORIES_HTML, "Stories"]
  ];
  const types = {
    "Journal article": "cohen2022 marx2022 baxter2003 braysher1976 doughty2007 kingsford1993 kingsford1999 mitchell1973 pedler2014 pedler2014c ponder1989 waterman1992 costelloe2003 habeck2014 knighton1994 rai2026b bye1978 devogel2004 fasullo2013 poulter2014 ummenhofer2015 cohen2018 cohen2011 croke1999 dulhunty1982 leon2012 magee2004 rai2026a",
    "Book or chapter": "badman1991a badman1991b badman1991c badman1991d kemper1991 read1991 arnold1991 kotwicki1986 kotwicki1995 bonython1989 sprigg1991 litchfield1991 stuart1991",
    "Report or assessment": "evans2024 gssa1962 keppel2013 wager2000 bom2025 review1 review2 birdlife2024",
    "News or commentary": "pedler2014c dew2018 abc2012 abc2025 lonelyplanet2018 qcl2018 qld2019 qld2022 nntt2012",
    "Legal determination": "dodd2012 ahchee2014 eringa2008 gepp2017 lander2012 dieri2014",
    "Manuscript in preparation": "faraon2026"
  };
  const areas = {
    "Lake": "waterman1992 dewpark birdlife2024 leycboat devogel2004 magee2004 kotwicki1991 kotwicki1995 satc abc2012 abc2025 dtcreation cohen2022 marx2022 bye1978 dulhunty1982 rai2026a leon2012 cohen2018 kingsford1993 baxter2003 bonython1989 kotwicki1986 faraon2026",
    "Tributary": "kingsford1999 knighton1994 costelloe2003 rai2026b croke1999",
    "Basin": "alec review1 review2 dcceew dewagreement qld2019 qld2022 aiatsismap gssa1962 wager2000 evans2024 habeck2014 bom2025 qldparl2023 kingsford2023 faraon2026"
  };
  const places = {cohen2022:"Williams Point, Madigan Gulf", dulhunty1982:"Belt Bay, Madigan Gulf, Jackboot Bay", rai2026b:"Cooper Creek", knighton1994:"Cooper Creek", costelloe2003:"Diamantina River"};
  const matchingLabels = (groups, key) => Object.keys(groups).filter(label => groups[label].split(" ").includes(key));
  const normalize = value => value.toLowerCase().replace(/kati\s*thanda\s*[-–—]?\s*(lake\s*eyre)?/g, "lake eyre").replace(/\s+/g, " ").trim();

  function init() {
    const form = document.getElementById("library-filters");
    if (form.dataset.ready) return;
    const records = new Map();
    const aliases = new Map();
    for (const [html, topic] of pages) {
      const template = document.createElement("template");
      template.innerHTML = html;
      for (const item of template.content.querySelectorAll("li[id*='ref-']")) {
        const key = item.id.split("ref-").pop();
        const link = item.querySelector("a[href]");
        const url = link?.getAttribute("href");
        if (link) link.remove();
        const citation = item.textContent.trim();
        const doi = url?.match(/doi\.org\/(.+)/i)?.[1].toLowerCase();
        const identity = (doi && aliases.get(doi)) || aliases.get(citation) || key;
        aliases.set(citation, identity);
        if (doi) aliases.set(doi, identity);
        if (!records.has(identity)) {
          const scope = matchingLabels(areas, key);
          records.set(identity, {
            citation, url, topics: [], contexts: [],
            areas: scope.length ? scope : ["Regional, broader or unspecified"],
            type: matchingLabels(types, key)[0] || "Other source", places: places[key] || ""
          });
        }
        const record = records.get(identity);
        if (!record.url) record.url = url;
        record.topics.push(topic);
        record.contexts.push([topic, "#" + item.id]);
      }
    }
    const items = [...records.values()].sort((a,b) => a.citation.localeCompare(b.citation,"en"));
    for (const [name, values] of Object.entries({topic:items.flatMap(r=>r.topics), area:items.flatMap(r=>r.areas), type:items.map(r=>r.type)})) {
      for (const value of [...new Set(values)].sort()) form.elements[name].add(new Option(value, value));
    }
    function render() {
      const terms = normalize(form.elements.query.value).split(" ").filter(Boolean);
      const list = document.getElementById("library-results");
      list.replaceChildren();
      for (const r of items) {
        const haystack = normalize([r.citation,r.places,...r.topics,...r.areas].join(" "));
        if (!terms.every(t=>haystack.includes(t))) continue;
        if (form.elements.topic.value && !r.topics.includes(form.elements.topic.value)) continue;
        if (form.elements.area.value && !r.areas.includes(form.elements.area.value)) continue;
        if (form.elements.type.value && r.type !== form.elements.type.value) continue;
        const row = document.createElement("li");
        row.append(r.citation);
        const links = document.createElement("div");
        const addLink = (label,href) => {
          const a = document.createElement("a");
          a.href = href; a.textContent = label; links.append(a);
        };
        if (r.url) addLink(/\.pdf(?:$|\?)/i.test(r.url) ? "Read full text (PDF)" : /doi\.org/i.test(r.url) ? "Publisher record (DOI)" : "View source", r.url);
        for (const [label,href] of r.contexts) addLink(label,href);
        row.append(links); list.append(row);
      }
      const n = list.children.length;
      document.getElementById("library-count").textContent = n ? n + (n === 1 ? " reference" : " references") : "No matching references. Try fewer filters or a broader search.";
    }
    form.addEventListener("input",render);
    form.addEventListener("submit",e=>e.preventDefault());
    form.addEventListener("reset",()=>requestAnimationFrame(render));
    form.dataset.ready = "true";
    render();
  }
  return {init};
})();
