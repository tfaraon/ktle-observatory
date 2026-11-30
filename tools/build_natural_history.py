#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Construit frontend/natural_history.js a partir d'un texte structure.

Pour modifier la partie Natural History : editer REFS et SECTIONS ci-dessous,
puis lancer  python tools/build_natural_history.py

Chaque citation est une cle : {c:a,b} donne une citation entre
parentheses, {n:a} une citation narrative. Une cle inconnue fait echouer
la construction, ce qui interdit toute reference inventee ou orpheline.
"""

import html
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "frontend" / "natural_history.js"

# cle : (forme courte, forme narrative, reference complete, lien)
REFS = {
    "marx2022": ("Marx et al. 2022", "Marx et al. (2022)",
        "Marx, S.K. et al. (2022) Dust emissions from Kati Thanda-Lake Eyre: a review. <i>Transactions of the Royal Society of South Australia</i> 146, 168&ndash;206.",
        "https://doi.org/10.1080/03721426.2022.2054918"),
    "cohen2022": ("Cohen et al. 2022", "Cohen et al. (2022)",
        "Cohen, T.J. et al. (2022) Late Quaternary climate change in Australia&rsquo;s arid interior: evidence from Kati Thanda&ndash;Lake Eyre. <i>Quaternary Science Reviews</i>, 107635.",
        "https://doi.org/10.1016/j.quascirev.2022.107635"),
    "bonython1989": ("Bonython and Fraser 1989", "Bonython and Fraser (1989)",
        "Bonython, C.W. and Fraser, A.S. (eds) (1989) <i>The Great Filling of Lake Eyre in 1974</i>. Royal Geographical Society of Australasia, Adelaide.", None),
    "bye1978": ("Bye et al. 1978", "Bye et al. (1978)",
        "Bye, J., Dillon, P., Vanderberg, C. and Will, G. (1978) Bathymetry of Lake Eyre. <i>Transactions of the Royal Society of South Australia</i> 102, 85&ndash;89.", None),
    "cohen2011": ("Cohen et al. 2011", "Cohen et al. (2011)",
        "Cohen, T.J., Nanson, G.C., Jansen, J.D. et al. (2011) Continental aridification and the vanishing of Australia&rsquo;s megalakes. <i>Geology</i> 39, 167&ndash;170.", None),
    "cohen2018": ("Cohen et al. 2018", "Cohen et al. (2018)",
        "Cohen, T.J., Meyer, M.C. and May, J.-H. (2018) Identifying extreme pluvials in the last millennia using optical dating of single grains of quartz from shorelines on Australia&rsquo;s largest lake. <i>The Holocene</i>.",
        "https://doi.org/10.1177/0959683617715700"),
    "costelloe2003": ("Costelloe et al. 2003", "Costelloe et al. (2003)",
        "Costelloe, J.F., Grayson, R.B., Argent, R.M. and McMahon, T.A. (2003) Modelling the flow regime of an arid zone floodplain river, Diamantina River, Australia. <i>Environmental Modelling &amp; Software</i> 18, 693&ndash;703.",
        "https://doi.org/10.1016/S1364-8152(03)00071-9"),
    "croke1999": ("Croke et al. 1999", "Croke et al. (1999)",
        "Croke, J.C., Magee, J.W. and Wallensky, E.P. (1999) The role of the Australian monsoon in the western catchment of Lake Eyre, central Australia, during the last interglacial. <i>Quaternary International</i> 57&ndash;58, 71&ndash;80.", None),
    "devogel2004": ("DeVogel et al. 2004", "DeVogel et al. (2004)",
        "DeVogel, S.B., Magee, J.W., Manley, W.F. and Miller, G.H. (2004) A GIS-based reconstruction of late Quaternary paleohydrology: Lake Eyre, arid central Australia. <i>Palaeogeography, Palaeoclimatology, Palaeoecology</i> 204, 1&ndash;13.",
        "https://doi.org/10.1016/S0031-0182(03)00690-4"),
    "dewpark": ("DEW n.d.a", "DEW (n.d.a)",
        "Department for Environment and Water, South Australia (n.d.a) Kati Thanda-Lake Eyre National Park. Park information.",
        "https://www.environment.sa.gov.au/parks/Find_a_Park/Browse_by_region/flinders-ranges-outback/kati-thanda-lake-eyre-national-park"),
    "dewsprings": ("DEW n.d.b", "DEW (n.d.b)",
        "Department for Environment and Water, South Australia (n.d.b) Wabma Kadarbu Mound Springs Conservation Park. Park information.",
        "https://www.parks.sa.gov.au/parks/wabma-kadarbu-mound-springs-conservation-park"),
    "dodd2012": ("<i>Dodd v State of South Australia</i> [2012] FCA 519", "<i>Dodd v State of South Australia</i> [2012] FCA 519",
        "<i>Dodd v State of South Australia</i> [2012] FCA 519. Federal Court of Australia, consent determination of native title, 22 May 2012.", None),
    "dulhunty1982": ("Dulhunty 1982", "Dulhunty (1982)",
        "Dulhunty, J.A. (1982) Holocene sedimentary environments in Lake Eyre, South Australia. <i>Journal of the Geological Society of Australia</i> 29, 437&ndash;442.", None),
    "evans2024": ("Evans et al. 2024", "Evans et al. (2024)",
        "Evans, T.J., Bishop, C., Symington, N.J., Halas, L., Hansen, J.W.H., Norton, C.J., Hannaford, C. and Lewis, S.J. (2024) <i>Cenozoic geology, hydrogeology, and groundwater systems: Kati Thanda&ndash;Lake Eyre Basin</i>. Record 2024/05, Geoscience Australia, Canberra.",
        "https://doi.org/10.26186/147422"),
    "fasullo2013": ("Fasullo et al. 2013", "Fasullo et al. (2013)",
        "Fasullo, J.T., Boening, C., Landerer, F.W. and Nerem, R.S. (2013) Australia&rsquo;s unique influence on global sea level in 2010&ndash;2011. <i>Geophysical Research Letters</i> 40, 4368&ndash;4373.", None),
    "gssa1962": ("Geological Survey of South Australia 1962", "the Geological Survey of South Australia (1962)",
        "Geological Survey of South Australia (1962) Investigations of Lake Eyre. Part 1: the sediments of the Lake Eyre Basin, evaporites and brines, their constitution and age. Report Book 54/00153.",
        "https://catalog.sarig.sa.gov.au/document/rb5400153"),
    "habeck2014": ("Habeck-Fardy and Nanson 2014", "Habeck-Fardy and Nanson (2014)",
        "Habeck-Fardy, A. and Nanson, G.C. (2014) Environmental character and history of the Lake Eyre Basin, one seventh of the Australian continent. <i>Earth-Science Reviews</i> 132, 39&ndash;66.", None),
    "keppel2013": ("Keppel et al. 2013", "Keppel et al. (2013)",
        "Keppel, M., Karlstrom, K., Love, A., Priestley, S., Wohling, D. and De Ritter, S. (eds) (2013) <i>Hydrogeological Framework of the Western Great Artesian Basin</i>, Volume 1. National Water Commission, Canberra.", None),
    "knighton1994": ("Knighton and Nanson 1994", "Knighton and Nanson (1994)",
        "Knighton, A.D. and Nanson, G.C. (1994) Flow transmission along an arid zone anastomosing river, Cooper Creek, Australia. <i>Hydrological Processes</i> 8, 137&ndash;154.",
        "https://doi.org/10.1002/hyp.3360080205"),
    "kotwicki1986": ("Kotwicki 1986", "Kotwicki (1986)",
        "Kotwicki, V. (1986) <i>Floods of Lake Eyre</i>. Engineering and Water Supply Department, Adelaide.", None),
    "kotwicki1991": ("Kotwicki and Isdale 1991", "Kotwicki and Isdale (1991)",
        "Kotwicki, V. and Isdale, P. (1991) Hydrology of Lake Eyre, Australia: El Ni&ntilde;o link. <i>Palaeogeography, Palaeoclimatology, Palaeoecology</i> 84, 87&ndash;98.", None),
    "kotwicki1995": ("Kotwicki and Kundzewicz 1995", "Kotwicki and Kundzewicz (1995)",
        "Kotwicki, V. and Kundzewicz, Z.W. (1995) Hydrological uncertainty: floods of Lake Eyre. In: Kundzewicz, Z.W. (ed.) <i>New Uncertainty Concepts in Hydrology and Water Resources</i>. Cambridge University Press, Cambridge.", None),
    "leycboat": ("LEYC 2012", "the Lake Eyre Yacht Club (2012)",
        "Lake Eyre Yacht Club (2012) Boating history: sailing a dry lake, shipwreck on a wet lake. Chronology compiled from published sources and first-person accounts, updated 1 June 2012.",
        "https://lakeeyreyc.com/boathist.html"),
    "leychome": ("LEYC n.d.", "the Lake Eyre Yacht Club (n.d.)",
        "Lake Eyre Yacht Club (n.d.) Home page: foundation and aims of the club.",
        "https://lakeeyreyc.com/home.html"),
    "leon2012": ("Leon and Cohen 2012", "Leon and Cohen (2012)",
        "Leon, J.X. and Cohen, T.J. (2012) An improved bathymetric model for the modern and palaeo Lake Eyre. <i>Geomorphology</i> 173&ndash;174, 69&ndash;79.", None),
    "magee2004": ("Magee et al. 2004", "Magee et al. (2004)",
        "Magee, J.W., Miller, G.H., Spooner, N.A. and Questiaux, D. (2004) Continuous 150 k.y. monsoon record from Lake Eyre, Australia: insolation-forcing implications and unexpected Holocene failure. <i>Geology</i> 32, 885&ndash;888.", None),
    "nntt2012": ("NNTT 2012", "the National Native Title Tribunal (2012)",
        "National Native Title Tribunal (2012) Arabana native title claim resolved in South Australia. News release, 22 May 2012.",
        "https://www.nntt.gov.au/News-and-Publications/latest-news/Pages/ArabananativetitleclaimresolvedinSouthAustralia.aspx"),
    "poulter2014": ("Poulter et al. 2014", "Poulter et al. (2014)",
        "Poulter, B., Frank, D., Ciais, P. et al. (2014) Contribution of semi-arid ecosystems to interannual variability of the global carbon cycle. <i>Nature</i> 509, 600&ndash;603.", None),
    "rai2026a": ("Rai et al. 2026a", "Rai et al. (2026a)",
        "Rai, A.K., Cohen, T.J., Armon, M. and Marx, S.K. (2026a) Volumetric analysis of a playa lake using SWOT data: an improved understanding of the inflows to Kati Thanda-Lake Eyre. <i>Journal of Hydrology</i> 676, 135652.",
        "https://doi.org/10.1016/j.jhydrol.2026.135652"),
    "rai2026b": ("Rai et al. 2026b", "Rai et al. (2026b)",
        "Rai, A.K., Cohen, T.J., Armon, M. and Marx, S.K. (2026b) SWOT satellite assessment for monitoring the extreme 2025 floods in Australia&rsquo;s inland Channel Country. <i>Environmental Research Letters</i> 21, 064013.",
        "https://doi.org/10.1088/1748-9326/ae530f"),
    "satc": ("SATC n.d.", "the South Australian Tourism Commission (n.d.)",
        "South Australian Tourism Commission (n.d.) Kati Thanda-Lake Eyre National Park.",
        "https://southaustralia.com/products/flinders-ranges-and-outback/attraction/kati-thandalake-eyre-national-park"),
    "ummenhofer2015": ("Ummenhofer et al. 2015", "Ummenhofer et al. (2015)",
        "Ummenhofer, C.C., Sen Gupta, A., England, M.H., Taschetto, A.S., Briggs, P.R. and Raupach, M.R. (2015) How did ocean warming affect Australian rainfall extremes during the 2010/2011 La Ni&ntilde;a event? <i>Geophysical Research Letters</i> 42, 9942&ndash;9951.", None),
    "badman1991a": ("Badman 1991a", "Badman (1991a)",
        "Badman, F.J. (1991a) Introduction. In: Badman, F.J., Arnold, B.K. and Bell, S.L. (eds) <i>A Natural History of the Lake Eyre Region: A Visitor&rsquo;s Guide</i>, pp. 1&ndash;10. National Parks and Wildlife Service, Northern Consultative Committee, Port Augusta.",
        None),
    "sprigg1991": ("Sprigg 1991", "Sprigg (1991)",
        "Sprigg, R.C. (1991) Geological summary. In: Badman, F.J., Arnold, B.K. and Bell, S.L. (eds) <i>A Natural History of the Lake Eyre Region: A Visitor&rsquo;s Guide</i>, pp. 11&ndash;16. National Parks and Wildlife Service, Northern Consultative Committee, Port Augusta.",
        None),
    "badman1991d": ("Badman 1991d", "Badman (1991d)",
        "Badman, F.J. (1991d) Mound springs. In: Badman, F.J., Arnold, B.K. and Bell, S.L. (eds) <i>A Natural History of the Lake Eyre Region: A Visitor&rsquo;s Guide</i>, pp. 51&ndash;58. National Parks and Wildlife Service, Northern Consultative Committee, Port Augusta.",
        None),
    "arnold1991": ("Arnold 1991", "Arnold (1991)",
        "Arnold, B.K. (1991) National parks. In: Badman, F.J., Arnold, B.K. and Bell, S.L. (eds) <i>A Natural History of the Lake Eyre Region: A Visitor&rsquo;s Guide</i>, pp. 59&ndash;60. National Parks and Wildlife Service, Northern Consultative Committee, Port Augusta.",
        None),
    "litchfield1991": ("Litchfield 1991", "Litchfield (1991)",
        "Litchfield, L. (1991) Local history and lifestyle. In: Badman, F.J., Arnold, B.K. and Bell, S.L. (eds) <i>A Natural History of the Lake Eyre Region: A Visitor&rsquo;s Guide</i>, pp. 62&ndash;66. National Parks and Wildlife Service, Northern Consultative Committee, Port Augusta.",
        None),
}

# Titre, identifiant, paragraphes. Aucun tiret cadratin ni tiret espace
# comme ponctuation : les en-dash ne servent qu'aux intervalles et aux
# noms composes.
SECTIONS = [
("The lake", "nh-lake", [
"Kati Thanda&ndash;Lake Eyre occupies the lowest ground on the Australian continent, some 700&nbsp;km north of Adelaide, where the floor of Belt Bay lies about 15.2&nbsp;m below sea level {c:dewpark}. It is the terminal lake of the Lake Eyre Basin, an internally draining catchment of about 1.14&nbsp;million km&sup2; that gathers water from Queensland, the Northern Territory, New South Wales and South Australia {c:kotwicki1986,evans2024}. Lake Eyre North, some 144&nbsp;km long and 77&nbsp;km wide, joins Lake Eyre South, 64&nbsp;km by 24&nbsp;km, through the narrow Goyder Channel, and together the two cover about 9,700&nbsp;km&sup2; when water reaches their shores {c:dewpark,rai2026a}. Its salt crust, up to 460&nbsp;mm thick, was estimated in 1991 to weigh some 400 million tonnes {c:badman1991a}.",
"{fig:lake-from-space|Kati Thanda holding water after the 2025 flood, seen in shortwave infrared, where water reads dark and the salt crust bright.}",
"For most of any decade the lake is a white plain of salt, reached by floodwater on average once every eight years yet filled to capacity only three times in the past 160 years {c:dewpark}. Each filling turns a salt desert into one of the largest and most productive wetlands on the continent for as long as the water lasts, and it is this alternation, rather than any settled state, that defines the lake: its geology, its hydrology and its living communities are all organised around rare, large and unpredictable floods.",
"The dual name, adopted in 2012, joins the Arabana name Kati Thanda to the one given in honour of Edward John Eyre, who reached the region in 1840. The sections that follow gather what the published literature records of the lake&rsquo;s country and people, its geology and deep history, and its water and climate. Its plants and animals, which live with its cycles of flood and drought, have their own part, <a href=\"#fauna-flora\">Fauna and flora</a>, and the <a href=\"#modelling\">Modelling</a> pages follow the lake as it is now, from satellite measurements and hydrodynamic models.",
"{fig:salt-crust|The salt crust of the lake bed, up to 460 mm thick, which the floodwaters dissolve and the sun rebuilds after every filling.}",
]),
("Country and people", "nh-country", [
"Kati Thanda lies on Arabana country, and on 22&nbsp;May 2012, sitting on country at Finniss Springs west of Marree, the Federal Court recognised the native title of the Arabana people over some 68,823&nbsp;km&sup2; of northern South Australia, an area that takes in the lake, the Wabma Kadarbu mound springs and the towns of Marree and William Creek {c:dodd2012,nntt2012}. The claim had been lodged in 1998, and the determination recognised non-exclusive rights to access and live on the land, to camp, and to hunt and fish. Kati Thanda&ndash;Lake Eyre National Park is managed in partnership with the Arabana and Dieri peoples, and recreational access to the lake bed is not permitted {c:satc}. The <a href=\"#culture\">Aboriginal culture</a> part of this site names the nations around the lake and across its basin, and the <a href=\"#catchment\">Catchment</a> part follows the rivers that feed it.",
"Knowledge of the lake&rsquo;s stories belongs to Arabana people, part of it restricted to initiated people, and it is not reproduced here; the Arabana Aboriginal Corporation is the proper place to begin for anyone wishing to learn more. Some Arabana place names are in public use, and the Department for Environment and Water gives them at the mound springs west of Lake Eyre South, where Thirrka (Blanche Cup) and Pirdali-nha (The Bubbler) rise beside Wabma Kadarbu, an extinct spring mound whose name means &lsquo;snake&rsquo;s head&rsquo; and which is central to the Arabana creation story for the site {c:dewsprings}.",
"European interest in the lake was long bound up with the idea of an inland sea, which explorers of the early nineteenth century set out to find {c:cohen2018}; Charles Sturt hauled a whaleboat on a dray in 1844&ndash;1846 and abandoned it near Depot Glen {c:leycboat}. Water in this country repeatedly outran those who came to meet it. In 1857 the colonial government sent the Surveyor-General with a flat-bottomed punt after George Goyder reported water at Lake Blanche, to the south-east, only for it to dry within four months, and in 1922 G.H. Halligan, having flown over Kati Thanda when it was a third full, returned by camel with a boat to find it dry {c:leycboat}.",
"European exploration and settlement followed the line of the mound springs, the only permanent water over most of the country before dams and bores, and so did the Overland Telegraph Line, completed in 1872 with telegraph stations at the Strangways and Peake springs, the old Ghan railway, which reached Oodnadatta in 1891, and the southern part of the Oodnadatta Track {c:badman1991d,litchfield1991}. Elder and Stuckey introduced camels to the region in 1866, the year Lutheran missionaries arrived on Cooper Creek {c:litchfield1991}. {n:badman1991a} described three broad phases of seasons since settlement: wet years from the early 1860s to 1918, which encouraged an over-optimistic view of what the country could carry; an extremely dry phase from 1918 to 1949, when grazing and rabbits, then at their peak, caused the most severe degradation; and, after myxomatosis decimated the rabbits in the 1950s, a recovery that long-term residents judged, in 1991, to have left the country in better condition than twenty years earlier.",
"Boats reached the lake in numbers only with the great filling of 1974, which brought the first north to south crossing, the first yacht and, in May 1976, a sailing regatta at Level Post Bay {c:leycboat}. The Lake Eyre Yacht Club, founded in April 2000, has since collected accounts of fillings and of boating on the lake {c:leychome,leycboat}. The hard salt crust served a very different purpose in 1964, when Donald Campbell drove Bluebird-Proteus CN7 across it on 17&nbsp;July to set a land speed record of 648.7&nbsp;km/h.",
"Protection of the lake began in 1967 with the Elliot Price Conservation Park on the Hunt Peninsula, named after Elliot Price of neighbouring Muloorina Station, and in 1985 the Lake Eyre National Park took in the whole bed of Lake Eyre North and part of the Tirari Desert west of the Birdsville Track {c:arnold1991}, the park that now bears the lake&rsquo;s dual name. The minor filling of 1989 had already drawn visitors to its shores in unprecedented numbers {c:arnold1991}.",
"{fig:marree-track|The Birdsville Track near Marree, the route that follows the line of the mound springs and that Cooper Creek floods cut from time to time.}",
]),
("Geology and landscape", "nh-geology", [
"Kati Thanda is the present depocentre of the Lake Eyre Basin, a Cenozoic sedimentary basin that drapes older rocks including the Mesozoic Eromanga and Palaeozoic Cooper basins {c:evans2024}. The focus of subsidence has migrated through the Cenozoic, from near the Queensland and Northern Territory border towards the southern Simpson Desert by the late Neogene and on to its present position beneath the lake, and the succession it left behind records a change from the wetter landscapes of the Palaeogene to the aridity of today {c:evans2024,habeck2014}.",
"Folding in the early Tertiary raised broad anticlinal domes, such as those of Moomba and Innamincka, which turned the main drainage lines aside: the Cooper and the Diamantina follow synclinal valleys around them before breaking through the arch that carries the Marree&ndash;Birdsville Track into the lake&rsquo;s depression, and the same structures trap much of the oil and gas of the deeper Cooper and Eromanga basins {c:sprigg1991}.",
"The Palaeogene Eyre Formation, up to about 185&nbsp;m of fluvial sand that forms the basin&rsquo;s regional aquifer, is overlain by the broadly contemporaneous Namba and Etadunna formations of the Callabonna and Tirari sub-basins, up to 265&nbsp;m and 180&nbsp;m thick respectively, the Namba acting as a regional aquitard {c:evans2024}. Beneath the lake the modern sediments are remarkably thin, less than about 4.5&nbsp;m over the deflated floor, and rest directly on dolomite of the Etadunna Formation, which crops out east of the lake and carries a characteristic mammalian fauna {c:gssa1962}. Structures at or near the surface can be traced down into the underlying Eromanga and Cooper basins, and neotectonic features suggest that deformation continues to shape the basin {c:evans2024}.",
"The lake floor grades from about &minus;10&nbsp;m AHD in the far north to &minus;15&nbsp;m in the southern bays, some 110&nbsp;km away, and is broken by islands, inlets and peninsulas {c:leon2012,rai2026a}. {n:dulhunty1982} divided it into geomorphic zones that still frame its description: a northern saline playa, a slush zone where a thin skin of salt covers wet, gypsum-rich mud, and the deepest southern embayments of Belt Bay, Jackboot Bay and Madigan Gulf, where a hard halite crust can reach about half a metre in thickness. Because each filling dissolves and redeposits that salt, the lowest point of the lake is not fixed but shifts among these southern bays.",
"{fig:mound-spring|A mound spring of the Great Artesian Basin, on the arc that runs from Lake Callabonna to Dalhousie.}",
"The lake also sits over the south-western margin of the Great Artesian Basin, whose confined sandstone aquifers carry water westward from recharge areas in Queensland. Where faults cut the confining clays, or where those clays thin, the pressurised water reaches the surface as springs, and along the western and southern margins of the lake minerals precipitated around their vents have built the low mounds that give the mound springs their name {c:keppel2013}.",
"The permanent springs form an arc from near Lake Callabonna, by the New South Wales border, through Marree, Coward Springs, William Creek and Oodnadatta to Dalhousie near the Northern Territory border, and the four groups around Hermit Hill alone hold at least 350 vents, more than 40% of the State&rsquo;s total {c:badman1991d}. The oldest are extinct: Hamilton Hill and Beresford Hill are relics of a time when the artesian water stood under much greater pressure, left some 40&nbsp;m above the surrounding plain as the land around them eroded away {c:badman1991d}. The bores drilled from the turn of the twentieth century reached a peak discharge of 2,055 megalitres a day in 1914, against a total recharge of the Great Artesian Basin then estimated at 3,500 megalitres a day, and as the pressure fell many springs weakened or stopped flowing {c:badman1991d}.",
"{fig:geology-cross-section|Cross-section through the lake and its basin, showing the depression, its sediment fill and the Great Artesian Basin beneath.}",
]),
("A lake through time", "nh-deep-time", [
"Around 125,000 years ago, during the Last Interglacial, Lake Eyre stood at about +10&nbsp;m AHD and, joined to the Frome and Gregory system to the south-east, covered more than 35,000&nbsp;km&sup2; and held some 430&nbsp;km&sup3; of water, more than fourteen times the 30&nbsp;km&sup3; of the deepest historical filling in 1974 {c:devogel2004}. Its raised shorelines show that the lake was perennial during several phases of stronger monsoon, around 125, 80, 65 and 40 thousand years ago, when the Cooper and the Diamantina supplied most of its inflow {c:magee2004,devogel2004,croke1999}.",
"Because the lake integrates rainfall over so much of the continent, its history reads as a record of the Australian monsoon, and the 150,000-year record assembled by {n:magee2004} ends in an unexpected failure of the monsoon to reach the basin during the Holocene. Lake Mega-Frome, the coalesced Frome, Blanche, Callabonna and Gregory lakes, connected with Lake Eyre for the last time between about 50,000 and 47,000 years ago; its disconnection marks a shift towards aridity that coincided with the arrival of people on the continent and the demise of the megafauna {c:cohen2011}.",
"Fillings on the scale of 1974 nonetheless belong to the lake&rsquo;s recent behaviour rather than to historical accident: shorelines at or near that level have been dated by single-grain luminescence to within the last decades to centuries, in the first, preliminary chronology of such events {c:cohen2018}.",
"{fig:palaeo-lake-dieri|The extent of Lake Dieri, the deep lake that filled this basin during wetter phases, compared with the lake as it is today.}",
]),
("Water and climate", "nh-water", [
"Sediments at Williams Point on Madigan Gulf preserve a record of earlier lake environments {c:cohen2022}. When parts of the lake and its margins dry, exposed sediments can supply windblown dust {c:marx2022}.",
"Kati Thanda lies in the driest part of Australia, where rainfall averages little more than 120&nbsp;mm a year and varies greatly from one year to the next {c:keppel2013}. The basin&rsquo;s mean annual runoff, about 4&nbsp;km&sup3;, is the lowest of any major drainage basin in the world {c:kotwicki1995}, and almost all the water that reaches the lake has fallen far to the north, in the summer monsoon over Queensland.",
"That water travels by two great river systems from the north-east, the Georgina, Diamantina and Warburton, and the Thomson, Barcoo and Cooper, and by smaller rivers such as the Neales and the Macumba from the west {c:habeck2014}; the Diamantina, continuing as the Warburton, is the main contributor {c:kotwicki1986}. Gradients are extraordinarily low, about 2.7&nbsp;&times;&nbsp;10<sup>&minus;4</sup> on the Diamantina {c:costelloe2003}, and the rivers spread into anabranching channels, waterholes and floodplains where much of their flow is lost; on Cooper Creek, above a threshold of about a quarter of the flow duration, transmission losses exceed three quarters of the flow {c:knighton1994}. Rain that fell in Queensland may therefore take weeks or months to reach the lake, and much of it never arrives.",
"The Diamantina, which rises near Mount Isa and is joined in South Australia by the Georgina, flows into the State almost every year but often no further than Goyder Lagoon; it reaches the lake on average every two years, though often covering only a small part of its bed {c:badman1991a}. Cooper Creek, the largest of the rivers, seldom contributes much, because the lakes, swamps and broad floodplains of its lower course must fill first: its floods crossed the Birdsville Track ten times during the half century of the Kopperamanna and Killalpaninna missions, from 1866 to 1917, not once from 1918 to 1949, and nine times from 1951 to 1991, and between 1890 and 1991 they reached the lake eleven times, providing most of its water in 1950 {c:badman1991a}. From the south, the Frome rises near Mount Serle in the northern Flinders Ranges and passes Marree and Muloorina on its way to the lake, which it only occasionally reaches {c:badman1991a}.",
"The rhythm of filling follows the tropical Pacific: {n:kotwicki1991} linked the historical inflows to the El Ni&ntilde;o&ndash;Southern Oscillation, large fillings coinciding with strong La Ni&ntilde;a years, and {n:kotwicki1986} identified 1891, 1906, 1941, 1949&ndash;1951, 1953, 1955&ndash;1959 and 1963 as significant filling years. The greatest historical filling came in 1974, Australia&rsquo;s wettest year on record {c:ummenhofer2015}, when the lake reached depths of about 6&nbsp;m and held some 30&nbsp;km&sup3; {c:bye1978,kotwicki1986,bonython1989,devogel2004}. At that level Lake Eyre North was 5.7&nbsp;m deep at most and covered 8,430&nbsp;km&sup2;, Lake Eyre South 3.7&nbsp;m and 1,260&nbsp;km&sup2;, and of the water that entered between 1974 and 1976 some 38&nbsp;km&sup3; came down the Warburton, 2&nbsp;km&sup3; down the Cooper and 8&nbsp;km&sup3; from local rivers {c:badman1991a}. That year the Goyder Channel carried water from the northern lake to the southern; in 1984 and 1989 local rain filled Lake Eyre South instead, which overflowed northward and filled Lake Eyre North to 3.5&nbsp;m and 3.0&nbsp;m, the first time Europeans had seen the channel run from south to north {c:leycboat}. During the 1974 filling, water levels were recorded at five places in and between the lakes: a moderate wind of 30&nbsp;km an hour raised a wind tide of up to 0.6&nbsp;m on Lake Eyre North and 0.2&nbsp;m on Lake Eyre South, an effect that the shallow water and the flat bed make unusually large {c:kotwicki1986}. {n:badman1991a} gave a different account of 1984, attributing a minor filling to the western rivers alone, the Macumba, the Neales, Peake Creek and Douglas Creek, after up to 375&nbsp;mm of rain fell over their catchments in about a week.",
"When the lake is deep its water is about as saline as the sea, but it dissolves the crust beneath it and concentrates as it evaporates, until the remaining brine reaches saturation. Such wet years matter well beyond the basin: the greening of Australia&rsquo;s semi-arid interior in 2011 made a measurable contribution to the global land carbon sink {c:poulter2014}, and the water stored inland that year briefly lowered global mean sea level {c:fasullo2013}.",
"The most recent fillings have been observed as never before: in 2024 the lake reached a maximum extent of about 910&nbsp;km&sup2;, a depth of 1.42&nbsp;m and a volume of 0.82&nbsp;km&sup3;, measured directly from SWOT satellite altimetry {c:rai2026a}. The extreme floods of early 2025, the largest in at least fifty years in the Lake Eyre Basin, produced the highest flood ever recorded on Cooper Creek, surpassing 1974 with a peak discharge of 814&nbsp;GL a day and a floodplain up to 55&nbsp;km wide {c:rai2026b}. The Observatory takes up the story from there.",
"{fig:goyder-channel|The Goyder Channel, the narrow link through which water passes between Lake Eyre North and Lake Eyre South, in one direction or the other depending on the flood.}",
]),
]

CITE = re.compile(r"\{([cn]):([a-z0-9,]+)\}")
used = set()


def link(key, text, prefix="ref-"):
    if key not in REFS:
        sys.exit(f"Clé de citation inconnue : {key}")
    used.add(key)
    full = html.unescape(re.sub(r"<[^>]+>", "", REFS[key][2])).replace('"', "'").strip()
    return f'<a class="cite" href="#{prefix}{key}" title="{full}">{text}</a>'


def render(par, prefix="ref-"):
    def sub(m):
        kind, keys = m.group(1), m.group(2).split(",")
        if kind == "n":
            if len(keys) != 1:
                sys.exit("Une citation narrative ne prend qu'une clé")
            return link(keys[0], REFS[keys[0]][1] if keys[0] in REFS else keys[0], prefix)
        return "(" + "; ".join(link(k, REFS[k][0] if k in REFS else k, prefix)
                               for k in keys) + ")"
    return CITE.sub(sub, par)


# Garde-fou de style : pas de tiret comme ponctuation dans la prose
for title, _, pars in SECTIONS:
    for p in pars:
        plain = html.unescape(re.sub(r"<[^>]+>", "", CITE.sub("", p)))
        if "\u2014" in plain or " \u2013 " in plain or " - " in plain:
            sys.exit(f"Tiret de ponctuation dans « {title} » : {plain[:80]}")

# Trois pages, tirees de la meme source : les sections sont reparties
# entre les parties Lake, Natural history et People and country, et
# chacune n'emporte que les references qu'elle cite.
PAGES = [
    ("LAKE_HTML", "lake_page.js", "Lake", "Kati Thanda&ndash;Lake Eyre",
     "lk", ["nh-lake"]),
    ("NATURAL_HISTORY_HTML", "natural_history.js", "Natural history",
     "Geology and climate", "nh", ["nh-geology", "nh-deep-time", "nh-water"]),
    ("COUNTRY_HTML", "country.js", "People and country", "Country and people",
     "cp", ["nh-country"]),
]

ACK = ("Kati Thanda&ndash;Lake Eyre lies on the country of the Arabana people. We acknowledge "
       "the Arabana as the Traditional Owners of the lake and its surrounds, and pay our "
       "respects to their Elders past and present.")

by_id = {sid: (title, pars) for title, sid, pars in SECTIONS}
missing = [sid for _, _, _, _, _, ids in PAGES for sid in ids if sid not in by_id]
if missing:
    sys.exit(f"Sections inconnues : {missing}")
orphans = sorted(set(by_id) - {sid for _, _, _, _, _, ids in PAGES for sid in ids})
if orphans:
    sys.exit(f"Sections dans aucune page : {orphans}")

total_words = 0
for var, filename, eyebrow, title, prefix, ids in PAGES:
    used.clear()
    REF_PREFIX = f"{prefix}ref-"
    body, toc = [], []
    for sid in ids:
        sec_title, pars = by_id[sid]
        toc.append(f'<li><a href="#{sid}">{sec_title}</a></li>')
        body.append(f'<section class="nh-section" id="{sid}"><h3>{sec_title}</h3>')
        for par in pars:
            if par.startswith("{fig:"):
                slug, _, caption = par[5:-1].partition("|")
                if not re.fullmatch(r"[a-z0-9-]+", slug):
                    sys.exit(f"Identifiant de figure invalide : {slug}")
                body.append(f'<figure class="fig" data-fig="{slug}">'
                            f'<figcaption>{render(caption, REF_PREFIX)}</figcaption></figure>')
                continue
            body.append(f"<p>{render(par, REF_PREFIX)}</p>")
        body.append("</section>")
    toc.append(f'<li><a href="#{prefix}-references">References</a></li>')

    def sort_key(k):
        return re.sub(r"<[^>]+>", "", REFS[k][2]).lower()

    refs_html = []
    for k in sorted(used, key=sort_key):
        _, _, full, url = REFS[k]
        extra = (f' <a href="{url}" target="_blank" rel="noopener">'
                 f'{html.escape(url.replace("https://", ""))}</a>') if url else ""
        refs_html.append(f'<li id="{REF_PREFIX}{k}">{full}{extra}</li>')

    guide = ""
    if var == "NATURAL_HISTORY_HTML":
        guide = ('<p>Ancient rivers, lake sediments and former shorelines record how this basin changed through time. '
                 'Start with the landscape below, then follow the dated shorelines into the past.</p>'
                 '<p>Start with <a href="#nhref-habeck2014">the basin overview</a>, '
                 '<a href="#nhref-evans2024">the geological synthesis</a> and '
                 '<a href="#nhref-cohen2018">the shoreline dating study</a>. '
                 '<a href="#library-geology">Browse geology and climate references</a>.</p>')
    page = f"""<article class="panel nh-article">
<div class="panel-head">
<p class="eyebrow">{eyebrow}</p>
<h2>{title}</h2>
</div>
<div class="nh-layout">
<aside class="nh-toc" aria-label="Contents">
<p class="nh-toc-title">Contents</p>
<ol>{''.join(toc)}</ol>
</aside>
<div class="nh-body prose-body">
<p class="nh-acknowledgement">{ACK}</p>{guide}
{''.join(body)}
<section class="nh-section" id="{prefix}-references"><h3>References</h3>
<ol class="nh-references">{''.join(refs_html)}</ol>
</section>
</div>
</div>
</article>"""

    js = ("/* Page construite a partir d'une source structuree dont chaque citation\n"
          " * est verifiee contre la liste des references. Injectee par app.js. */\n"
          f"const {var} = {json.dumps(page, ensure_ascii=False)};\n")
    (OUT.parent / filename).write_text(js, encoding="utf-8")
    words = len(re.sub(r"<[^>]+>", " ", "".join(body)).split())
    total_words += words
    print(f"{filename} : {len(ids)} section(s), {words} mots, {len(used)} références citées")

print(f"total : {total_words} mots sur {len(SECTIONS)} sections")
