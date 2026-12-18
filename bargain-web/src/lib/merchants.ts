// Curated merchant registry for /stores/[slug] SEO pages.
//
// Each entry turns a bare deal grid into a real page: unique copy, buying
// tips, FAQ JSON-LD. `retailers` lists the API retailer keys that should
// feed the page (deals merge across keys). `network`/`programStatus`
// document how clicks monetize so future agents know which merchants pay
// out and which need program joins (see .devin/NEEDS_HUMAN.md).

export type MerchantStatus = "joined" | "joinable" | "direct" | "none";

export interface Merchant {
  slug: string; // URL slug — must match retailerSlug() output
  name: string;
  retailers: string[]; // API retailer keys feeding this page
  network: "amazon" | "impact" | "cj" | "awin" | "rakuten" | "epn" | "avantlink" | "own" | "none";
  programStatus: MerchantStatus;
  category: string;
  tagline: string;
  about: string[]; // unique paragraphs — the substance that keeps the page from being thin
  tips: string[];
  faqs: { q: string; a: string }[];
}

export const MERCHANTS: Record<string, Merchant> = {
  amazon: {
    slug: "amazon",
    name: "Amazon",
    retailers: ["amazon"],
    network: "amazon",
    programStatus: "joined",
    category: "Marketplace",
    tagline: "The biggest deal surface on earth — if you know where the markdowns hide.",
    about: [
      "Amazon's list price is rarely the real price. The same product can swing 20-40% over a few weeks, and the deepest discounts hide behind three surfaces most shoppers never check: Lightning Deals (time-boxed, limited-stock offers that expire in hours), Amazon Warehouse (open-box and returned items graded by condition at steep markdowns), and Subscribe & Save (5-15% off repeat household items, cancellable after the first delivery).",
      "Timing matters more than luck. Prime Day in July and Prime Big Deal Days in October are the two biggest sitewide events, but category sales run constantly — electronics dip hardest around new-model launches, and household staples cycle every few weeks. Prices also drop quietly the week after big events when leftover inventory clears.",
      "Our scanners watch price history rather than advertised banners, so the deals below are marked down against their own recent averages — not an inflated 'was' price the seller typed in. When a third-party seller is involved, check the seller rating and ship-from location before checkout; the best price on paper isn't always the best buy.",
    ],
    tips: [
      "Compare the Lightning Deal price against the item's 90-day average — not every lightning deal is actually a deal.",
      "Amazon Warehouse items graded 'Like New' are usually open-box returns at 20-30% off with the same return policy.",
      "Add items to your cart and check back during Prime Day / Big Deal Days — saved items surface price drops fastest.",
    ],
    faqs: [
      {
        q: "Does Amazon have promo codes?",
        a: "Rarely for products — most Amazon discounts are automatic markdowns, Lightning Deals, or clip coupons shown on the product page. Codes circulate mostly for Amazon services (Audible, subscriptions) rather than goods.",
      },
      {
        q: "When are Amazon's biggest sales?",
        a: "Prime Day (July) and Prime Big Deal Days (October) are the tentpoles, followed by Black Friday/Cyber Monday week. Deep discounts also appear unannounced — that's why tracking beats waiting for events.",
      },
      {
        q: "Are 'was' prices on Amazon real?",
        a: "Not always. List prices can be set by sellers. We compare current prices to the item's tracked reference data so the discount percentages you see here reflect a real markdown.",
      },
    ],
  },

  walmart: {
    slug: "walmart",
    name: "Walmart",
    retailers: ["walmart"],
    network: "impact",
    programStatus: "joined",
    category: "Big Box",
    tagline: "Rollbacks, flash deals, and the most aggressive clearance cadence in retail.",
    about: [
      "Walmart's deal engine runs on three rhythms. Rollbacks are the flagship markdown — flagged right on the product page and usually lasting weeks. Flash Deals are shorter online-only drops, often 24-72 hours, that tend to hit electronics, toys, and seasonal items. And clearance is continuous: stores and the website mark down overstock constantly, with the online clearance section refreshed most heavily at month-end and season changes.",
      "Walmart+ members get early access to the biggest drops — Black Friday deals typically open to members hours before everyone else, which is when the doorbusters actually sell out. Free shipping on most items doesn't require the membership, but early access is the real deal-hunting perk.",
      "Watch third-party sellers on Walmart Marketplace the same way you'd vet Amazon sellers: 'Sold and shipped by Walmart' is the safe default, while marketplace sellers vary. The Rollback and clearance filters on our feed below already screen for tracked discounts versus reference data.",
    ],
    tips: [
      "Sort clearance by biggest percentage drop — Walmart's online clearance goes deeper than in-store tags because it clears distribution-center stock.",
      "Major events (Black Friday, Walmart+ Week) open early for Walmart+ members — the best SKUs are gone before the public window.",
      "Check the pickup option: some clearance prices are cheaper for in-store pickup than shipped.",
    ],
    faqs: [
      {
        q: "How often does Walmart update deals?",
        a: "New Rollbacks and Flash Deals appear daily, with the largest drops around holidays and Walmart+ member events. Our feed refreshes continuously as new markdowns are detected.",
      },
      {
        q: "Does Walmart price match Amazon?",
        a: "Walmart.com will price match identical in-stock items sold and shipped by Amazon at checkout. It has to be the exact same item, size, and color — and marketplace sellers don't count.",
      },
      {
        q: "Do Walmart deals need a membership?",
        a: "No — almost everything is open to all shoppers. Walmart+ mainly adds early access windows for big events, free shipping with no minimum, and fuel discounts.",
      },
    ],
  },

  ador: {
    slug: "ador",
    name: "ADOR",
    retailers: ["ador"],
    network: "impact",
    programStatus: "joined",
    category: "Fashion",
    tagline: "Boutique women's fashion with constant flash-sale pricing.",
    about: [
      "ADOR is an online women's fashion label — dresses, loungewear, and occasion pieces in the $20-$60 range — that runs one of the most aggressive promo cadences in boutique e-commerce. Sitewide percentage-off codes are the norm rather than the exception, and clearance cycles turn over quickly as new collections land.",
      "The real pricing pattern: list prices are set assuming a discount, so a 'sale' of 30-40% off is closer to everyday pricing, while genuinely strong buys show up in the clearance section at 60%+ off or during stacked-code events where a percent-off code applies to already-reduced items. New customer offers (usually an extra 10-15% for email signup) stack on top in most cases.",
      "Because sizing and return windows matter more for boutique fashion than the sticker price, the deals worth grabbing are on styles you already know fit — checking the size chart per item is worth the extra minute since cuts vary across their dress lines.",
    ],
    tips: [
      "Clearance section first — markdowns past 50% happen weekly as styles rotate out.",
      "Signup codes (email/SMS) usually stack with sitewide sales for the best total discount.",
      "Check the size chart on every item — ADOR cuts aren't consistent across collections.",
    ],
    faqs: [
      {
        q: "Does ADOR have coupon codes?",
        a: "Yes — sitewide percentage codes are frequent, and an email/SMS signup code stacks in most cases. Watch for codes that apply on top of sale prices for the deepest cuts.",
      },
      {
        q: "Is ADOR legit?",
        a: "ADOR is a real boutique fashion retailer shipping from the US. As with any online fashion label, check recent reviews for the specific item and expect standard e-commerce return terms.",
      },
      {
        q: "When does ADOR run its biggest sales?",
        a: "End-of-season clearances and holiday events (Black Friday, Memorial Day, Fourth of July) run deepest, with flash codes appearing most weekends.",
      },
    ],
  },

  target: {
    slug: "target",
    name: "Target",
    retailers: ["target"],
    network: "impact",
    programStatus: "joinable",
    category: "Big Box",
    tagline: "Weekly-ad deals plus Circle offers that stack into real savings.",
    about: [
      "Target discounts come in layers. The weekly ad (running Sunday through Saturday) sets the baseline — buy-one-get-one offers, gift-card-with-purchase bundles, and category sales. On top of that, Target Circle offers add percent-off or dollar-off coupons that clip in the app and stack on ad prices. A RedCard takes another 5% off almost everything, every day.",
      "Clearance is where Target quietly shines. End-cap clearance tags start at 15-30% off and step down week by week — 30%, 50%, sometimes 70% — until the item disappears. Seasonal resets (post-holiday, end of summer, back-to-school) trigger the steepest cuts. Online clearance doesn't always mirror store tags, so both channels are worth watching.",
      "The deal timing to know: gift-card promos on household staples are effectively 15-25% off if you'd shop there anyway; toy and electronics markdowns concentrate around holidays; and Circle Week events (a few times a year) layer extra percentage offers across thousands of items at once.",
    ],
    tips: [
      "Stack: weekly-ad price + Target Circle offer + RedCard 5% is the standard triple-stack.",
      "Gift-card-with-purchase bundles on staples are effectively cash back — treat them like a discount.",
      "Clearance steps down weekly — if an end-cap tag says 30%, check back in 7 days for 50%.",
    ],
    faqs: [
      {
        q: "Do Target Circle offers stack with sale prices?",
        a: "Yes — Circle offers apply on top of weekly-ad and clearance prices, and a RedCard takes another 5% after that. It's one of the most stack-friendly systems in retail.",
      },
      {
        q: "Does Target price match?",
        a: "Target price matches identical items at select competitors (including Amazon and Walmart.com) at checkout or within 14 days of purchase.",
      },
      {
        q: "When is Target's clearance deepest?",
        a: "Post-holiday resets and seasonal transitions — late January, post-Easter, back-to-school, and post-Christmas clearance regularly hit 50-70% off.",
      },
    ],
  },

  lowes: {
    slug: "lowes",
    name: "Lowe's",
    retailers: ["lowes", "lowe's"],
    network: "own",
    programStatus: "joinable",
    category: "Home Improvement",
    tagline: "Appliances, tools, and seasonal markdowns worth timing.",
    about: [
      "Lowe's discount cycle is predictable once you know it. Major appliances go deepest during the big holiday events — Memorial Day, Fourth of July, Labor Day, Black Friday — when bundle rebates and instant savings stack into genuine 30-40% cuts. Tool deals (DeWalt, Craftsman, Kobalt) cluster around Father's Day and the winter holidays.",
      "Clearance tags (the yellow shelf labels in-store, and the clearance section online) mark down overstock continuously. Online clearance often has deeper selection than any single store because it clears regional distribution inventory. 'Was/now' pricing on the site is real — Lowe's publishes both prices — but the best finds are discontinued SKUs at final markdown.",
      "MyLowe's Rewards (free) adds member pricing and points on purchases, and verified military members get an everyday 10% discount — one of the few standing discounts that still exists in big-box retail. Price matching against identical online competitors is honored at checkout.",
    ],
    tips: [
      "Buy big appliances at the four major holiday events — the rebate bundles are where the real money is.",
      "Discontinued-tool clearance hides in the online clearance section — filter by department.",
      "Military members: verify once for the standing everyday discount instead of waiting for sales.",
    ],
    faqs: [
      {
        q: "Does Lowe's price match?",
        a: "Yes — identical in-stock items from major online and local competitors are matched at checkout, including Amazon and HomeDepot.com.",
      },
      {
        q: "Is there a Lowe's military discount?",
        a: "Verified service members get an everyday discount through MyLowe's — enroll online once and it's applied at checkout automatically.",
      },
      {
        q: "When does Lowe's have appliance sales?",
        a: "Memorial Day, July 4th, Labor Day, and Black Friday are the four anchor events, with smaller promos most weekends.",
      },
    ],
  },

  costco: {
    slug: "costco",
    name: "Costco",
    retailers: ["costco"],
    network: "none",
    programStatus: "none",
    category: "Warehouse Club",
    tagline: "No coupons, no promo codes — just price tags that encode the markdowns.",
    about: [
      "Costco runs no coupon codes, no promo emails, no affiliate program — its whole model is thin-margin pricing baked into the shelf price. The savings intel is entirely in the price tag: items ending in .97 are markdowns (the store's way of clearing stock), prices ending in .00 or .88 typically signal manager specials or final clearance, and an asterisk in the corner means the item isn't being reordered — once it's gone, it's gone.",
      "The monthly savings booklet ('Instant Savings') is the closest thing to a sale cycle — new books drop roughly every month with instant rebates applied automatically at checkout, no clipping needed. Online-only items on Costco.com frequently beat warehouse prices on big-ticket categories like furniture and appliances, though some prices embed a shipping markup.",
      "Because Costco never discounts via codes, our tracked Costco deals below are price-drop detections and genuinely marked-down inventory — the .97 endings and disappearing-stock items worth grabbing before they're gone.",
    ],
    tips: [
      ".97 ending = markdown, .00/.88 = final clearance, asterisk = last stock — read the tag before you wait.",
      "Instant Savings booklets rotate monthly — appliances and seasonal gear rotate through on a predictable cadence.",
      "Costco.com sometimes undercuts the warehouse on furniture and appliances — compare both before a big buy.",
    ],
    faqs: [
      {
        q: "Does Costco have coupons?",
        a: "No — Costco has never used coupons or promo codes. The monthly Instant Savings booklet applies discounts automatically at checkout.",
      },
      {
        q: "What does .97 mean on a Costco price tag?",
        a: "It marks a clearance markdown — the item is being discounted to move. Pair it with an asterisk and it means once current stock sells, it's not coming back.",
      },
      {
        q: "Is Costco online pricing the same as in-warehouse?",
        a: "Often not — online prices can be higher (shipping built in) or lower (online-only promos). Big-ticket items are worth checking in both channels.",
      },
    ],
  },

  macys: {
    slug: "macys",
    name: "Macy's",
    retailers: ["macys"],
    network: "cj",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "One Day Sales, Friends & Family events, and deep clearance rotations.",
    about: [
      "Macy's promotion calendar is one of retail's most aggressive. One Day Sales (which actually run two days) hit every few weeks with doorbuster pricing. Friends & Family events offer a flat ~30% off most departments several times a year — the closest thing to a sitewide discount Macy's runs. Star Rewards members earn points toward Star Money, which stacks on top.",
      "The department-store markdown ladder matters here: prices step down through clearance stages until items hit 'Last Act' or final-closeout pricing — often 60-80% below original retail. The catch is size/selection thinning out at each step, so the sweet spot is the second markdown rather than the last.",
      "Exclusions are the fine print that trips people up: most percent-off codes exclude beauty, designer brands, electronics, and doorbusters. The deals below are detected markdowns on real inventory — not inflated-list theater — so the discount shown is against the item's actual recent price.",
    ],
    tips: [
      "Friends & Family (~30% off) is the recurring high-value event — stack it on already-reduced clearance for the deepest totals.",
      "Second markdown is the sweet spot: big cut, decent sizes left. Final closeout means slim pickings.",
      "Read code exclusions — beauty and doorbusters almost always sit out percent-off promos.",
    ],
    faqs: [
      {
        q: "How often does Macy's have sales?",
        a: "Nearly constantly — One Day Sales run every few weeks, Friends & Family several times a year, and clearance rotates continuously.",
      },
      {
        q: "Do Macy's coupons work on clearance?",
        a: "Some do — Friends & Family codes usually apply to clearance, while most percent-off codes exclude doorbusters and beauty. Check the code's exclusion list.",
      },
      {
        q: "What is Macy's Star Rewards?",
        a: "The free loyalty program — members earn points on purchases that convert to Star Money, usable like cash on future orders, stacking with sale prices.",
      },
    ],
  },

  kohls: {
    slug: "kohls",
    name: "Kohl's",
    retailers: ["kohls", "kohl's"],
    network: "impact",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "Kohl's Cash math is the whole game — earn windows are the real sale dates.",
    about: [
      "Kohl's pricing is a system, not a sticker. The core mechanic is Kohl's Cash: during earn windows you collect $10 per $50 spent, redeemable on a later visit. Combined with Kohl's Rewards (5% back as Kohl's Cash on every purchase) and frequent stackable percent-off coupons, the effective discount on a well-timed order regularly reaches 40-50%.",
      "The weekly rhythm: percent-off codes (15%/20%/30% tiers, cardholders usually get the top tier) rotate constantly. The biggest events are the Kohl's Cash earn periods — Black Friday week doubles earn rates, making it the highest-value shopping window of the year. Buying during an earn window and spending the cash on already-clearance items is the standard veteran move.",
      "Watch the exclusions — like most department stores, name brands (Nike, Under Armour, Levi's in some promos) sit out percent-off codes. The deals below track discounts on Kohl's inventory, so pair them with a live coupon and an earn window for the full stack.",
    ],
    tips: [
      "Buy during Kohl's Cash earn windows — the $10-per-$50 return is a built-in second discount.",
      "Stack percent-off code + Kohl's Rewards + Kohl's Cash redemption — that's the full triple.",
      "Name-brand exclusions are common; clearance prices still count toward Kohl's Cash earning.",
    ],
    faqs: [
      {
        q: "How does Kohl's Cash work?",
        a: "During earn periods you get $10 Kohl's Cash per $50 spent, redeemable during a later redemption window. It works on nearly everything including clearance — it's effectively a deferred ~20% return.",
      },
      {
        q: "Do Kohl's coupons work on all brands?",
        a: "No — premium brands (Nike, Under Armour, select others) are commonly excluded from percent-off codes. They still earn Kohl's Cash and apply during redemption windows.",
      },
      {
        q: "When is the best time to shop Kohl's?",
        a: "Kohl's Cash earn windows — especially Black Friday week, when earning rates double. Then spend the earned cash on clearance during the redemption period.",
      },
    ],
  },

  ebay: {
    slug: "ebay",
    name: "eBay",
    retailers: ["ebay"],
    network: "epn",
    programStatus: "joinable",
    category: "Marketplace",
    tagline: "Daily Deals, Certified Refurbished, and auction dynamics that reward patience.",
    about: [
      "eBay's deals surface splits into three channels. The Daily Deals page curates discounted new items from vetted sellers — usually electronics, tools, and refurbished gear at real markdowns. eBay Refurbished covers inspected-and-warrantied returns from certified sellers at 30-50% off new. And the auction core still produces the deepest prices when a listing ends at an off-peak hour.",
      "Best Offer is underused leverage — most BIN listings with the option accept 5-15% below ask for a polite offer. For auctions, the math favors patience: listings ending Sunday evening see the most bids, while weekday-morning endings consistently close lower.",
      "Site-wide coupon events (usually 5-20% off select categories or sellers) drop a few times a year and stack on already-low prices — they're announced on the homepage and via email. Authenticity Guarantee on sneakers, watches, and trading cards adds real protection on the categories where counterfeits were historically the risk.",
    ],
    tips: [
      "Bid weekday mornings, not Sunday nights — endings in low-traffic windows close cheaper.",
      "Best Offer below ask by 5-15% is routinely accepted — always try it before paying list.",
      "Certified Refurbished carries a warranty — it beats used-at-your-own-risk pricing once you factor the risk.",
    ],
    faqs: [
      {
        q: "Does eBay have coupon codes?",
        a: "Yes, periodically — site-wide codes for 5-20% off select categories or sellers appear a few times a year and apply at checkout. They're time-limited and category-scoped.",
      },
      {
        q: "Is eBay Refurbished safe?",
        a: "eBay Certified Refurbished items are inspected by vetted sellers and carry a warranty — it's a different risk class than regular used listings.",
      },
      {
        q: "What is eBay's Authenticity Guarantee?",
        a: "Sneakers, watches, trading cards, and select categories route through eBay's authenticators before reaching you — the service is included on qualifying items.",
      },
    ],
  },

  aliexpress: {
    slug: "aliexpress",
    name: "AliExpress",
    retailers: ["aliexpress"],
    network: "cj",
    programStatus: "joined",
    category: "Marketplace",
    tagline: "Stackable coins and coupons — the deepest discounts reward the stack.",
    about: [
      "AliExpress pricing is a stacking game. Store coupons (issued per seller) combine with platform coupons (AliExpress-issued) and coins (earned via daily check-ins and games) — a properly stacked order routinely runs 20-40% below listed price. 'Choice' items add fixed shipping and faster delivery for a small premium that's usually worth it.",
      "The calendar events that matter: the 11.11 Global Shopping Festival (November 11) is the biggest sale of the year by a wide margin, with the Anniversary Sale (March), mid-year sale (June), and Black Friday as secondary peaks. Prices genuinely drop during events — unlike many retailers, base prices are low enough that event cuts produce standout numbers.",
      "The tradeoff is lead time and seller vetting. Shipping runs days-to-weeks depending on fulfillment channel; 'AliExpress Selection' and Choice listings ship fastest. Store ratings above 95% positive with hundreds of orders are the safe floor. Our feed flags markdowns versus tracked reference data so the discounts shown are screened against tracked prices.",
    ],
    tips: [
      "Stack all three layers: store coupon + platform coupon + coins — check your coupon wallet before checkout.",
      "11.11 is the year's deepest event; prices in the days just before it often inflate to 'discount' from — compare against history.",
      "Filter sellers above ~95% positive with real order counts — the cheapest listing isn't the safest.",
    ],
    faqs: [
      {
        q: "Do AliExpress coupons stack?",
        a: "Yes — store coupons, platform coupons, and coins combine on the same order, which is where the deep effective discounts come from.",
      },
      {
        q: "How long does AliExpress shipping take?",
        a: "Days to a few weeks depending on the fulfillment channel — 'Choice' and selection items arrive fastest. Check the estimated delivery date on each listing.",
      },
      {
        q: "Is AliExpress reliable?",
        a: "The platform's buyer protection covers non-delivery and not-as-described items. Stick to high-rated sellers with order volume and check item reviews with photos.",
      },
    ],
  },

  woot: {
    slug: "woot",
    name: "Woot",
    retailers: ["woot"],
    network: "amazon",
    programStatus: "joined",
    category: "Daily Deals",
    tagline: "One-day-only prices on overstock — blink and they're gone.",
    about: [
      "Woot is Amazon's daily-deal outlet — one of the oldest deal formats on the web. Each day brings a rotating slate of genuinely discounted items (electronics, home goods, apparel, tools) that disappear when the clock runs out or stock does. Prices are typically clearance-level because the inventory is exactly that: overstock, open-box, and end-of-life SKUs.",
      "The Woot-Off is the signature event — a rapid-fire deal carousel where new items rotate every 30 minutes (or instantly when one sells out), marked by the flashing lights. Condition matters here: listings clearly grade 'New', 'Refurbished', or 'Open Box', and refurbished carries its own warranty terms worth reading.",
      "Amazon Prime members get free standard shipping on Woot — the membership link makes deals on heavier items actually work. Because everything is time-boxed, the deals we surface from Woot have the shortest half-life in our feed; when you see one worth grabbing, it usually means today.",
    ],
    tips: [
      "Woot deals expire daily — check early, the good SKUs don't wait for lunch.",
      "Refurbished grading is honest but read the warranty terms per item.",
      "Prime accounts ship free on Woot — link it before buying anything heavy.",
    ],
    faqs: [
      {
        q: "Is Woot owned by Amazon?",
        a: "Yes — Amazon bought Woot in 2010. It operates independently as a daily-deals site, and Prime members get free shipping on Woot orders.",
      },
      {
        q: "What is a Woot-Off?",
        a: "A rapid-fire deal event where new items rotate every ~30 minutes or when stock runs out — the site runs flashing lights to signal one is live.",
      },
      {
        q: "Are Woot items new or refurbished?",
        a: "Both — every listing is clearly labeled New, Refurbished, or Open Box. Refurbished items include their own warranty terms stated on the listing.",
      },
    ],
  },

  office_depot: {
    slug: "office-depot",
    name: "Office Depot",
    retailers: ["office_depot"],
    network: "none",
    programStatus: "none",
    category: "Office Supplies",
    tagline: "Weekly-ad markdowns and clearance on office tech and furniture.",
    about: [
      "Office Depot's discount pattern is weekly-ad-driven: new markdowns rotate in each Sunday covering office supplies, tech accessories, paper, and furniture. The clearance section online carries deeper cuts — 40-60% off discontinued tech and furniture — than any single store because it clears regional warehouse stock.",
      "The loyalty program pays 2% back in rewards on most purchases with periodic bonus categories, and members get access to exclusive pricing events. Furniture and seating see the biggest swings — clearance desks and chairs regularly drop below half of original retail.",
      "Tech items here run hot-and-cold: peripherals and accessories get genuinely aggressive markdowns while laptops and tablets usually match rather than beat big-box competitors. The deals below compare current prices with tracked reference data, helping screen real markdowns from routine weekly repricing.",
    ],
    tips: [
      "Check the weekly ad cycle — new markdowns land Sundays.",
      "Clearance furniture is the hidden value: desks and chairs at 50%+ off are common.",
      "Rewards members get periodic exclusive pricing events worth timing around.",
    ],
    faqs: [
      {
        q: "Does Office Depot have coupons?",
        a: "Yes — regular percent-off and dollar-off coupons circulate for office supplies and furniture, usually excluding tech and doorbusters.",
      },
      {
        q: "When does Office Depot have sales?",
        a: "Weekly ad sales refresh every Sunday; biggest events are back-to-school (July-August) and Black Friday.",
      },
      {
        q: "Does Office Depot price match?",
        a: "They match identical in-stock items from major competitors including Amazon and Staples.",
      },
    ],
  },

  best_buy: {
    slug: "best-buy",
    name: "Best Buy",
    retailers: ["best_buy"],
    network: "none",
    programStatus: "none",
    category: "Electronics",
    tagline: "Deal of the Day, open-box steals, and member-early-access events.",
    about: [
      "Best Buy's deal surface is predictable in structure if not content. The Deal of the Day is a genuine daily markdown (usually one flagship item plus a handful of secondary ones). Open-box items — store returns graded by condition — run 10-20% below new with the same return policy and often full warranty coverage.",
      "My Best Buy members (free tier) get early access to major sales events, and the paid tiers add exclusive pricing plus longer return windows. Black Friday doorbusters go live for members days before the public window — that's when the good SKUs move. Price matching is available at checkout against identical items at major competitors including Amazon.",
      "Seasonal peaks: Black Friday week and the holiday season are the biggest, with January clearance on TVs post-CES announcement, back-to-college (August) on laptops and dorm gear, and Super Bowl-adjacent TV sales in January-February. The feed below tracks discounts against tracked reference data.",
    ],
    tips: [
      "Open-box 'Excellent' grade is nearly new at 10-20% off — same return window applies.",
      "Free My Best Buy membership unlocks early event access — the doorbusters sell out in the member window.",
      "January is TV season: post-CES clearance hits last year's models hard.",
    ],
    faqs: [
      {
        q: "Does Best Buy price match Amazon?",
        a: "Yes — identical in-stock items sold/shipped by Amazon are matched at checkout or within the return period.",
      },
      {
        q: "Are Best Buy open-box items reliable?",
        a: "Open-box items are graded by condition and carry the same return policy as new. 'Excellent' grade units are typically indistinguishable from new.",
      },
      {
        q: "When are Best Buy's biggest sales?",
        a: "Black Friday week is the peak, with January TV clearance, August back-to-college, and holiday-season daily deals as the secondary peaks.",
      },
    ],
  },

  samsclub: {
    slug: "samsclub",
    name: "Sam's Club",
    retailers: ["samsclub"],
    network: "impact",
    programStatus: "joinable",
    category: "Warehouse Club",
    tagline: "Instant Savings booklets and member-only pricing — the quiet Costco rival.",
    about: [
      "Sam's Club discounts through its monthly Instant Savings booklet — member-only markdowns applied automatically at checkout, no coupons to clip. New books drop roughly every month with a predictable rotation through appliances, electronics, tires, and seasonal categories. 'Shocking Values' are the shorter flash markdowns that appear between booklets.",
      "Membership tiers matter: Club (base) gets access pricing; Plus adds early shopping hours, free shipping on most online items, and pharmacy/optical perks. Early-morning Plus hours are genuinely useful during big events — doorbuster inventory moves before regular hours start.",
      "Scan & Go (phone checkout) is worth using not just for convenience — some app-only prices and gas discounts route through it. Online, SamsClub.com runs exclusive deals not mirrored in-club, especially on furniture and larger appliances.",
    ],
    tips: [
      "Instant Savings books rotate monthly — appliances and tires appear on a dependable cadence.",
      "Plus membership's early hours are the real perk during holiday doorbusters.",
      "SamsClub.com exclusive deals aren't in the club — check online even if you shop in person.",
    ],
    faqs: [
      {
        q: "Does Sam's Club take coupons?",
        a: "No — like Costco, discounts come through the monthly Instant Savings booklet applied automatically at checkout.",
      },
      {
        q: "What's the difference between Club and Plus membership?",
        a: "Plus adds early shopping hours, free shipping on most items, and extra pharmacy/optical discounts — worth it mainly for early access to big events.",
      },
      {
        q: "Can I shop Sam's Club online without membership?",
        a: "Most online items require membership, though select promotions occasionally open to non-members with a surcharge.",
      },
    ],
  },

  adorama: {
    slug: "adorama",
    name: "Adorama",
    retailers: ["adorama"],
    network: "impact",
    programStatus: "joinable",
    category: "Photo & Electronics",
    tagline: "Camera-store pricing with VIP rewards and legit deal-of-the-day drops.",
    about: [
      "Adorama is the New York camera-and-electronics institution — the other half of the B&H rivalry. The deal structure: a rotating deal-of-the-day section with real markdowns on photo, video, audio, and computing gear, plus bundle deals that package accessories at below-combined pricing. VIP360 (their rewards program) earns points on purchases and unlocks member pricing on select items.",
      "The used department is the hidden value — rated-condition used gear (E+ to X grades) at meaningful discounts with a 30-day return policy and store warranty on many items. For camera bodies and lenses especially, used-stock pricing moves fast when the next model launches.",
      "Adorama bundles frequently beat the sum of parts: camera body + lens + card + bag packages priced below buying separately. Flash sales around NAB, holiday season, and new-product announcements are the peak windows. Education discounts apply for verified students and educators on eligible lines.",
    ],
    tips: [
      "Bundles beat parts — check the kit pricing even when you only want the body.",
      "Used department grades are honest; E+ to X-rated gear is where the value is.",
      "New-model announcements push prior-gen prices down fast — that's the window.",
    ],
    faqs: [
      {
        q: "Is Adorama legit?",
        a: "Yes — an established NYC photo/electronics retailer since 1974, authorized dealer for major brands, with standard return terms.",
      },
      {
        q: "Does Adorama have a rewards program?",
        a: "VIP360 earns points on purchases and includes member-exclusive pricing and perks on eligible items.",
      },
      {
        q: "Does Adorama price match?",
        a: "They evaluate price-match requests on authorized-dealer identical items — ask before checkout rather than assuming.",
      },
    ],
  },

  newegg: {
    slug: "newegg",
    name: "Newegg",
    retailers: ["newegg"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics",
    tagline: "Shell Shockers, combo deals, and the deepest PC-component markdowns online.",
    about: [
      "Newegg is still the specialist for PC components and peripherals. Shell Shocker deals are daily flash markdowns — real ones, often 30-50% on components and accessories. Combo deals (CPU+motherboard, GPU+monitor) discount the pair below individual pricing, and promo codes rotate constantly on select SKUs.",
      "EggPoints (the free loyalty program) earns on purchases, and Newegg Premier adds expedited shipping plus returns perks. Watch marketplace sellers as on any platform — 'Shipped and sold by Newegg' is the safer default versus marketplace listings.",
      "Peak windows: Black Friday/Cyber Monday on components, and post-launch dips when new GPU/CPU generations push prior-gen pricing down. Memory and storage prices cycle with NAND/DRAM markets — tracking beats timing by feel, which is what the deal feed below is for.",
    ],
    tips: [
      "Shell Shockers rotate daily — component deals worth grabbing don't last to evening.",
      "Combo-ups on CPU+board or GPU+monitor beat separate buys more often than not.",
      "Prefer 'Sold by Newegg' over marketplace sellers for returns and warranty.",
    ],
    faqs: [
      {
        q: "Does Newegg have promo codes?",
        a: "Yes — per-product and category promo codes rotate constantly, alongside Shell Shocker flash prices that need no code.",
      },
      {
        q: "Is Newegg safe for marketplace purchases?",
        a: "Prefer 'Shipped and sold by Newegg' — marketplace sellers vary in reliability and return handling.",
      },
      {
        q: "When are PC parts cheapest on Newegg?",
        a: "Black Friday week is the deepest; new GPU/CPU launches also push prior-gen prices down quickly.",
      },
    ],
  },

  lenovo: {
    slug: "lenovo",
    name: "Lenovo",
    retailers: ["lenovo"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "Weekly eCoupons and doorbusters — never pay Lenovo list price.",
    about: [
      "Lenovo list prices are a fiction — the real price is whatever the current eCoupon produces. Weekly rotating codes take 30-50% off ThinkPads, IdeaPads, and Legion gaming machines, with deeper doorbuster events around holidays. A laptop 'marked' $1,400 realistically sells for $700-900 most weeks.",
      "The coupon mechanics: codes apply at checkout and rotate weekly, with different codes for different product families. Doorbusters add instant savings on top in event windows. Lenovo Perks (free) earns points toward future purchases, and verified students/military/teachers get standing discount programs.",
      "Same-model variance matters: ThinkPad X1 Carbon pricing depends on config — RAM and soldered storage can't be upgraded later on many models, so the deal that's $100 cheaper but half the RAM is no deal. The feed below tracks actual markdowns across configurations.",
    ],
    tips: [
      "Never buy at list — a weekly eCoupon of 30-50% off is always live for some product family.",
      "RAM and storage are soldered on most models — buy the config you'll need in three years.",
      "Doorbusters stack on eCoupon pricing during events — that's the absolute floor.",
    ],
    faqs: [
      {
        q: "Why is Lenovo always 'on sale'?",
        a: "List prices are deliberately high — weekly eCoupons of 30-50% produce the real price. There's always a code running.",
      },
      {
        q: "Does Lenovo offer student discounts?",
        a: "Yes — verified students, teachers, and military get standing discount programs that stack with some promos.",
      },
      {
        q: "When are Lenovo's biggest sales?",
        a: "Black Friday/Cyber Monday and back-to-school are the peaks, with doorbuster events most major holidays.",
      },
    ],
  },

  samsung: {
    slug: "samsung",
    name: "Samsung",
    retailers: ["samsung"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics",
    tagline: "Trade-in stacking and member prices on phones, TVs, and appliances.",
    about: [
      "Samsung.com deals run on a different engine than retail stores: trade-in credits. The headline prices on flagship phones and tablets assume trading in an old device — the instant credit structure means a $1,200 phone lands at $500-700 with a qualifying trade. Read the fine print on which devices qualify and what condition grade each fetches.",
      "Weekly Deals rotate across TVs, appliances, monitors, and mobile — Samsung pushes its own direct-store pricing hardest because it owns the margin. Samsung Rewards adds points on every purchase. Standing discount programs cover students, educators, military, first responders, and corporate employees — verified once through the offers portal, worth real percentages on top of sales.",
      "Event peaks: pre-order windows for new flagships (February Unpacked, summer foldables) carry the strongest trade-in bonuses and free-storage upgrades; Black Friday deepens TV and appliance pricing to annual lows. Certified refurbished devices on the Samsung store carry a one-year warranty.",
    ],
    tips: [
      "Trade-in value is the swing factor — check what your device qualifies for before comparing the sticker.",
      "Pre-order windows carry the year's best phone deals: boosted trade-in + free storage upgrade.",
      "Verify student/military/corporate status once — the standing discount stacks with most sales.",
    ],
    faqs: [
      {
        q: "Does Samsung have promo codes?",
        a: "Occasionally — most discounts are instant savings, trade-in credits, or member pricing. Codes exist for select events but the trade-in system is the bigger lever.",
      },
      {
        q: "Is Samsung trade-in instant credit real?",
        a: "Yes — credit applies at checkout immediately, then you send the old device. If it fails condition check they charge back the difference, so grade honestly.",
      },
      {
        q: "When are Samsung phone deals best?",
        a: "Pre-order windows for new flagships offer boosted trade-in values and free upgrades — better than the phone's Black Friday price months later.",
      },
    ],
  },

  dell: {
    slug: "dell",
    name: "Dell",
    retailers: ["dell"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "Stackable coupons, doorbusters, and an outlet store that undercuts refurb prices.",
    about: [
      "Dell pricing is code-driven like Lenovo's: list prices assume a coupon, so the real comparison is the post-code total. Doorbuster events add limited-quantity instant savings, and Dell Rewards members earn 3-6% back toward future purchases. Sale events hit constantly — but the deepest windows are Black Friday, President's Day, and back-to-school.",
      "The Dell Outlet is the under-covered value channel: refurbished and scratch-and-dent systems at meaningful discounts with the same warranty as new in many cases, plus outlet-exclusive coupon codes that stack. Stock rotates constantly, so outlet hunting rewards refresh-frequent checking.",
      "Config discipline matters as much as the discount: RAM/storage upgrade paths vary by model (XPS and Alienware increasingly soldered), and the cheapest config is sometimes under-spec for the price class. Compare the post-coupon price against spec-equivalent competitors, not just the percent off.",
    ],
    tips: [
      "List price is fiction — always shop with the current coupon applied at checkout.",
      "Dell Outlet + an outlet coupon undercuts refurb pricing elsewhere on business-class machines.",
      "Rewards members get early access to doorbusters — sign up before the big events.",
    ],
    faqs: [
      {
        q: "Does Dell have coupons?",
        a: "Constantly — percent-off and dollar-off codes for specific product families rotate weekly, plus doorbuster instant savings during events.",
      },
      {
        q: "Is Dell Outlet reliable?",
        a: "Dell Outlet sells refurbished/scratch-and-dent systems with warranty coverage similar to new in many cases — grading terms are on each listing.",
      },
      {
        q: "When are Dell's biggest sales?",
        a: "Black Friday, President's Day, back-to-school, and end-of-quarter pushes (March/June/September/December) reliably produce doorbusters.",
      },
    ],
  },

  eufy: {
    slug: "eufy",
    name: "eufy",
    retailers: ["eufy"],
    network: "impact",
    programStatus: "joined",
    category: "Smart Home",
    tagline: "Anker-family smart home gear with no-subscription pricing as the hook.",
    about: [
      "eufy is Anker's smart home brand — robot vacuums, security cameras, video doorbells, and smart locks. The brand's core pitch is no monthly fees: local storage cameras and doorbells where competitors charge subscriptions. That framing matters for deal math — a eufy camera at a modest discount often beats a cheaper competitor once you subtract the subscription cost over two years.",
      "Direct-store promotions are frequent: percentage-off codes (new-customer and seasonal), bundle discounts on multi-camera kits, and certified-refurbished sections that cut prices further with warranty. eufy's own site often undercuts its own Amazon listings during direct-sale events — checking both channels on the same product takes a minute and pays off regularly.",
      "Seasonal pattern: Black Friday and Prime-adjacent events produce the deepest cuts on flagship vacuums and camera kits; new-model launches push prior-gen prices down meaningfully. The deals below are tracked prices on eufy inventory — confirm the live merchant price before buying.",
    ],
    tips: [
      "Compare the no-subscription total over two years — eufy's fee-free model changes the math vs. Ring/Nest.",
      "Certified-refurbished gear carries warranty at a steep cut — worth it for cameras and doorbells.",
      "The brand's own site frequently undercuts its Amazon listings during direct sales.",
    ],
    faqs: [
      {
        q: "Is eufy the same as Anker?",
        a: "eufy is Anker Innovations' smart home brand — same parent company as the Anker charging/audio lines.",
      },
      {
        q: "Do eufy cameras need a subscription?",
        a: "No — that's the selling point. Most eufy security products store footage locally with no monthly fee, unlike Ring or Nest.",
      },
      {
        q: "When are eufy's biggest sales?",
        a: "Black Friday and Prime Day-adjacent events cut deepest on vacuum and camera kits.",
      },
    ],
  },

  bhphoto: {
    slug: "bhphoto",
    name: "B&H Photo",
    retailers: ["bhphoto", "b&h", "bh_photo"],
    network: "none",
    programStatus: "none",
    category: "Photo & Electronics",
    tagline: "DealZone drops and EDU discounts from the photo industry's other giant.",
    about: [
      "B&H Photo is the New York camera institution — half a century of photo, video, audio, and pro electronics. The DealZone is the daily-deal page: real markdowns rotating every 24 hours on lenses, bodies, storage, lighting, and accessories, sometimes 40%+ off. DealZone items move on stock, not the clock — popular items sell out before the day ends.",
      "B&H's standing programs matter more than its sales: EDU Advantage (free for verified students/educators) unlocks real discounts on major product lines year-round; the Payboo store card returns the sales-tax equivalent as a discount on eligible purchases — effectively tax-free shopping in most states.",
      "Used department grading (like Adorama's) is honest, ranging N to D ratings with warranty coverage on most items. B&H doesn't run big coupon culture — the DealZone, EDU program, Payboo savings, and used stock are the four real discount surfaces.",
    ],
    tips: [
      "DealZone refreshes daily — high-demand items sell out mid-day, not midnight.",
      "Students/educators: EDU Advantage is free and works year-round on real gear.",
      "Payboo returns the sales-tax equivalent — a silent ~8% off in most states on eligible items.",
    ],
    faqs: [
      {
        q: "Is B&H Photo legit?",
        a: "Yes — NYC institution since 1973, authorized dealer for every major photo/electronics brand, standard return terms.",
      },
      {
        q: "Does B&H have coupons?",
        a: "Not really — discounts come via the daily DealZone, EDU Advantage, Payboo tax-equivalent savings, and used-department pricing.",
      },
      {
        q: "What is B&H EDU Advantage?",
        a: "Free program for verified students and educators with real discounts on eligible gear year-round — worth joining before any big purchase.",
      },
    ],
  },

  stylevana: {
    slug: "stylevana",
    name: "Stylevana",
    retailers: ["stylevana"],
    network: "awin",
    programStatus: "joinable",
    category: "Beauty",
    tagline: "K-beauty at import prices — codes and clearance on authentic stock.",
    about: [
      "Stylevana is a Hong Kong-based retailer for Korean and Japanese beauty — skincare, makeup, and sunscreens at import prices that often undercut US retail significantly. The draw is authentic product at grey-market-avoiding prices with direct-from-brand sourcing claims.",
      "The discount structure is code-heavy: percent-off codes rotate constantly, vana-club points accrue on purchases, and sale events (anniversary, seasonal) push sitewide cuts. Shipping is the tradeoff — free above a threshold, but lead times run one to several weeks, so stock-up planning beats impulse buying.",
      "Watch for batch and expiry honesty: K-beauty has shelf-life concerns (especially sunscreens) — Stylevana generally maintains decent turnover but checking manufacturing-date stamps on arrival is smart practice. The deals below track discounts on their catalog.",
    ],
    tips: [
      "Combine sitewide codes with the sale section for the deepest effective discounts.",
      "Free-shipping threshold is worth hitting — group orders amortize the wait.",
      "Check manufacturing dates on arrival — skincare has real shelf-life.",
    ],
    faqs: [
      {
        q: "Is Stylevana authentic?",
        a: "Stylevana is an established HK-based retailer for K-beauty with direct-brand sourcing claims — a mainstream option for import skincare rather than a grey reseller.",
      },
      {
        q: "How long does Stylevana shipping take?",
        a: "One to several weeks to the US depending on the shipping tier — it's an import, so plan ahead rather than buying at the last minute.",
      },
      {
        q: "Does Stylevana have coupon codes?",
        a: "Yes — rotating sitewide percentage codes are a standing feature, stacking with sale-section markdowns.",
      },
    ],
  },

  nike: {
    slug: "nike",
    name: "Nike",
    retailers: ["nike"],
    network: "cj",
    programStatus: "joinable",
    category: "Athletic",
    tagline: "Member-only pricing, SNKRS drops, and end-of-season markdown events.",
    about: [
      "Nike's deal model is membership-first. Nike Membership (free) unlocks member pricing on select items, free shipping, and early access to sales and limited drops. There are no traditional promo codes in the usual sense — discounts come through the sale section, member-exclusive prices, and seasonal clearance events.",
      "The markdown cadence: end-of-season clearances hit hardest (winter/spring transitions), 'Extra % off sale' events appear a few times a year and apply to already-reduced items — that's where the deepest real prices land. SNKRS app drops are separate from deals entirely — hyped releases don't discount, they resell.",
      "Nike.com competes against its own retail partners — the same shoe often lives at a different price on Foot Locker or Dick's. For staples (Pegasus, Metcon, Air Force 1) checking Nike's sale section during extra-off events usually finds the floor. The deals below track detected markdowns on Nike inventory across channels.",
    ],
    tips: [
      "Join Nike Membership free — member pricing and early access beats waiting for codes that rarely exist.",
      "'Extra % off sale' events stack on reduced prices — that's the annual price floor on most staples.",
      "Same-shoe price varies across Nike.com and retail partners — always cross-check the sale section.",
    ],
    faqs: [
      {
        q: "Does Nike have promo codes?",
        a: "Rarely — Nike discounts via its sale section, member pricing, and occasional 'extra % off sale' events rather than promo codes.",
      },
      {
        q: "When does Nike have sales?",
        a: "End-of-season clearances plus extra-off events a few times a year; Black Friday week is the biggest single window.",
      },
      {
        q: "Is Nike Membership free?",
        a: "Yes — free to join, unlocks member pricing, free shipping, and early access to drops and sales.",
      },
    ],
  },

  adidas: {
    slug: "adidas",
    name: "adidas",
    retailers: ["adidas"],
    network: "impact",
    programStatus: "joinable",
    category: "Athletic",
    tagline: "adiClub early access and outlet markdowns on three-stripe staples.",
    about: [
      "adidas discounts through adiClub — the free membership program that unlocks member pricing, early sale access, and point-earning on purchases. The sale section is substantial and rotates weekly; 'extra % off' codes on already-reduced items appear regularly during event windows.",
      "Outlet-quality markdowns online: adidas runs a dedicated outlet/clearance section where last season's colorways and training staples drop 40-60%. Premium collabs and current-season staples (Samba, Ultraboost flagships) rarely discount deep — the deals concentrate in lifestyle and older performance lines.",
      "Timing: Black Friday and end-of-season transitions are the anchors; mid-season 'spend-and-save' events fill gaps. As with Nike, adidas competes against its own retail channel — the same shoe may sit lower at Foot Locker or Amazon, so the markdown tracking below is the honest way to catch real cuts versus list.",
    ],
    tips: [
      "adiClub is free — join before browsing; member pricing applies automatically at checkout.",
      "Extra-off-sale codes during events produce the real floor prices on staples.",
      "Collabs and current-season icons rarely discount — focus deal hunting on lifestyle/older performance lines.",
    ],
    faqs: [
      {
        q: "Does adidas have promo codes?",
        a: "Periodically — extra-percent-off-sale codes appear during event windows, applying to already-reduced items for the deepest effective cuts.",
      },
      {
        q: "What is adidas adiClub?",
        a: "The free membership program — member pricing, early sale access, and points on every purchase.",
      },
      {
        q: "When does adidas have its biggest sales?",
        a: "Black Friday and end-of-season clearances are the anchors, with mid-season spend-and-save events between them.",
      },
    ],
  },

  giftcards: {
    slug: "giftcards",
    name: "GiftCards.com",
    retailers: ["giftcards"],
    network: "rakuten",
    programStatus: "joined",
    category: "Gift Cards",
    tagline: "Discounted gift cards, promo codes, and rewards on brands you already buy.",
    about: [
      "GiftCards.com is the largest standalone gift-card marketplace — plastic and eGift cards for hundreds of brands, plus Visa and Mastercard prepaid cards. The deals here work differently than retail markdowns: instead of a store discounting its own goods, the savings come from promo codes on select card brands, rewards points on purchases, and periodic bonus-value offers.",
      "The pattern to watch is the promo-code cycle. GiftCards.com runs codes that take a percentage or flat amount off specific card families — dining, entertainment, and seasonal brands rotate through most often. Buying a discounted card for a store you were going to shop anyway is effectively a stacked discount: the card discount first, then whatever sale the store itself is running.",
      "GiftCards.com Rewards earns points on qualifying purchases, which accumulate toward future orders. For buyers who time it right — a promo-code window on a card for a store already running a sale — the effective double-discount is one of the few genuinely stackable plays in retail.",
    ],
    tips: [
      "Promo codes apply to specific card families — check which brands are in the current code's eligible list before assuming the discount applies.",
      "eGift cards deliver by email in minutes; physical cards ship free but take days — buy egifts when the store sale is time-limited.",
      "Stack: buy a discounted gift card, then use it during the retailer's own sale event for a double markdown.",
      "Rewards points post after purchase and can shave a few percent off future orders — they add up on repeat buys.",
    ],
    faqs: [
      {
        q: "Are discounted gift cards legit?",
        a: "Yes — GiftCards.com is an authorized seller, not a resale marketplace. Cards are issued by the retailer, so balances and terms are identical to buying in-store.",
      },
      {
        q: "How do GiftCards.com promo codes work?",
        a: "Codes apply to eligible card brands at checkout and rotate regularly. Each code names its eligible families — the discount shows before payment.",
      },
      {
        q: "Can I use a gift card during a store sale?",
        a: "Yes — gift cards spend like cash, so a discounted card used during a store sale stacks both discounts on the same purchase.",
      },
    ],
  },

  allpowers: {
    slug: "allpowers",
    name: "ALLPOWERS",
    retailers: ["allpowers"],
    network: "cj",
    programStatus: "joined",
    category: "Portable Power",
    tagline: "Portable power stations and solar panels — sitewide codes run almost constantly.",
    about: [
      "ALLPOWERS makes portable power stations, solar generators, and foldable solar panels — the budget-friendly end of the backup-power market. It's a direct-to-consumer brand, which means the pricing game is promo codes rather than retail markdowns: sitewide codes of 10-12% run almost continuously, with deeper regional or spend-threshold codes layered on top in sale windows.",
      "The deal mechanics are straightforward. A baseline sitewide code is nearly always live, seasonal events (holiday, new-product launches) push it higher or add flat-dollar thresholds, and refurbished/open-box listings appear occasionally at steeper cuts. Because power stations are high-ticket items, even a 10% code is worth real money — $40-80 on mid-range units.",
      "For buyers comparing against EcoFlow or Jackery, ALLPOWERS typically lands meaningfully cheaper per watt-hour. The trade-off is brand maturity — check warranty terms and the specific battery chemistry (LiFePO4 units are the better long-life buy) rather than comparing sticker prices alone.",
    ],
    tips: [
      "A sitewide 10-12% code is almost always live — never check out at list price.",
      "Regional codes (US/EU/FR) differ — use the one matching your storefront for the best rate.",
      "Spend-threshold codes (e.g. €50 over €400) beat percentage codes on large single-unit orders.",
      "Prefer LiFePO4 battery models for daily-cycle use — the longevity difference outweighs small price gaps.",
    ],
    faqs: [
      {
        q: "Does ALLPOWERS always have a promo code?",
        a: "Effectively yes — sitewide codes in the 10-12% range run continuously, with deeper event codes layered on during sales. List price is a starting point, not the real price.",
      },
      {
        q: "ALLPOWERS vs Jackery or EcoFlow?",
        a: "ALLPOWERS is usually cheaper per watt-hour of capacity. Jackery/EcoFlow have longer track records and broader service networks — compare warranty terms and battery chemistry, not just sticker price.",
      },
      {
        q: "Are refurbished ALLPOWERS units worth it?",
        a: "When listed, they carry meaningful extra discount. Check the warranty that applies to refurbished items specifically before buying — it can differ from new units.",
      },
    ],
  },

  dream_pairs: {
    slug: "dream-pairs",
    name: "Dream Pairs",
    retailers: ["dream_pairs"],
    network: "cj",
    programStatus: "joined",
    category: "Footwear",
    tagline: "Budget footwear family — Dream Pairs, Bruno Marc, Nortiv 8 — with permanent sitewide codes.",
    about: [
      "Dream Pairs is the umbrella brand behind a family of budget footwear labels — Dream Pairs for everyday styles, Bruno Marc for men's dress and casual, Nortiv 8 for outdoor and work boots, and AllSwifit for athleisure. The entire model is value pricing plus permanent promo codes: sitewide 20% codes run essentially all the time, and brand-specific exclusives push select lines to 30-40% off.",
      "The discount structure is simple: there's almost always a sitewide code, deeper codes apply to individual sub-brands, and exclusive sales on single labels (a Bruno Marc event, a Nortiv 8 hiking-boot push) rotate through on a schedule. Because base prices are already low — most pairs land under $50 before codes — the percent-off codes turn them into genuine bargain territory.",
      "The catch is the usual budget-footwear one: materials and construction are value-tier. Reviews matter more than brand name here — the highest-rated styles are legitimately good buys, while the untested new lines are worth approaching through the lowest-priced entry point first.",
    ],
    tips: [
      "A 20% sitewide code is essentially permanent — check for the current code before any purchase.",
      "Sub-brand exclusives (Bruno Marc, Nortiv 8, AllSwifit) run deeper than the sitewide code — match the code to the brand in your cart.",
      "Water shoes, hiking shoes, and seasonal styles get the steepest select-item discounts.",
      "Sort by review count — the proven styles at this price point are the real wins.",
    ],
    faqs: [
      {
        q: "Are Dream Pairs shoes good quality?",
        a: "They're value-tier footwear — the strongest styles earn thousands of positive reviews and are excellent for the price. Check reviews per style rather than expecting uniform quality across the catalog.",
      },
      {
        q: "What's the difference between Dream Pairs, Bruno Marc, and Nortiv 8?",
        a: "Same parent company, different lines: Dream Pairs is general footwear, Bruno Marc is men's dress/casual, Nortiv 8 is outdoor and work boots, AllSwifit is athleisure. Codes are often brand-specific.",
      },
      {
        q: "How often do Dream Pairs codes change?",
        a: "Sitewide codes run continuously and rotate periodically — there's effectively never a reason to pay the listed price.",
      },
    ],
  },

  andaseat: {
    slug: "andaseat",
    name: "AndaSeat",
    retailers: ["andaseat"],
    network: "cj",
    programStatus: "joined",
    category: "Gaming Furniture",
    tagline: "Gaming chairs and standing desks — flat-dollar codes that favor bigger carts.",
    about: [
      "AndaSeat sells gaming chairs, ergonomic office chairs, and standing desks — mid-to-premium seating priced in the $250-600 range. The promo pattern here favors flat-dollar codes over percentages: $30-off-$250 thresholds run constantly, which works out to roughly 10-12% on typical chair purchases and more on the standing-desk line.",
      "Because the codes are threshold-based, order size changes the math. A chair that just clears the $250 line gets the full benefit of the flat discount; smaller accessory-only orders may see better treatment under percentage-off event codes when those run. Premium series (Xtreme, Phantom, Kaiser) cycle through featured-product promos with dedicated codes.",
      "The competitive set is Secretlab, DXRacer, and the usual Amazon white-label chairs. AndaSeat's pricing with the standing codes applied typically undercuts Secretlab on equivalent features — worth comparing spec-for-spec (weight capacity, lumbar system, warranty years) rather than by model name alone.",
    ],
    tips: [
      "Flat $30-off codes are effectively ~12% on a $250 chair — they favor carts that just clear the threshold.",
      "Standing-desk bundles get their own codes — don't apply a chair code to a desk order without comparing.",
      "Premium series (Xtreme, Phantom) rotate through featured promos — waiting a few days can change the discount.",
      "Compare warranty years across brands — the difference between 2-year and 5-year coverage is real money on a daily-use chair.",
    ],
    faqs: [
      {
        q: "Is AndaSeat as good as Secretlab?",
        a: "Comparable spec-for-spec in the mid-range, typically cheaper after codes. Secretlab has the longer brand track record; AndaSeat's warranty and feature set per dollar is competitive.",
      },
      {
        q: "Do AndaSeat codes stack?",
        a: "No — one code per order. Compare the flat-threshold code against any active percentage event code and use whichever nets more on your cart size.",
      },
      {
        q: "What size AndaSeat should I buy?",
        a: "Check the weight/height rating per series — Kaiser and Xtreme lines cover larger frames. Buying under-rated for your size is the most common regret in this category.",
      },
    ],
  },

  h10_hotels: {
    slug: "h10-hotels",
    name: "H10 Hotels",
    retailers: ["h10_hotels"],
    network: "rakuten",
    programStatus: "joined",
    category: "Travel",
    tagline: "Spanish hotel chain — direct-booking promos beat the aggregators when they run.",
    about: [
      "H10 Hotels is a Spanish chain with properties across Spain, the Caribbean, and major European cities — beach resorts and urban hotels mostly in the three-to-five-star range. Booking direct is where the deals live: H10 runs direct-booking promo codes, member rates through its free Club H10 program, and seasonal offers that don't always propagate to the aggregator sites.",
      "The comparison that matters is direct-rate vs. OTA rate for the same room. H10's direct promos frequently undercut Booking/Expedia pricing on identical rooms — and Club H10 membership (free) adds a discount layer plus perks like welcome amenities. During seasonal campaigns the direct channel wins consistently enough to make checking it a default step.",
      "For US-based deal hunters, H10 is most relevant for Caribbean properties (Riviera Maya, Punta Cana, Jamaica) where its all-inclusive resorts price below the name-brand competition. Package rates bundled with promo codes can land meaningfully under the per-night rate the OTAs display.",
    ],
    tips: [
      "Join Club H10 (free) before booking — member rates apply on top of public promos.",
      "Compare the direct rate against the OTA rate for the same room and dates — H10 direct promos regularly undercut the aggregators.",
      "Caribbean all-inclusives are the strongest value in the portfolio — check package rates, not just nightly.",
      "Promo codes apply at booking on h10hotels.com — codes and Club discounts can coexist.",
    ],
    faqs: [
      {
        q: "Is it cheaper to book H10 direct?",
        a: "Often yes — H10's direct-booking promos and Club member rates frequently beat the same room on Booking or Expedia. Always compare both before committing.",
      },
      {
        q: "What is Club H10?",
        a: "H10's free loyalty program — instant member rates, booking discounts, and on-property perks. No stay requirement to join, so it works on your first booking.",
      },
      {
        q: "Where are H10's all-inclusive resorts?",
        a: "Riviera Maya, Punta Cana, and Jamaica — the chain's Caribbean portfolio. Package and promo pricing there is typically the deepest value.",
      },
    ],
  },

  new_balance: {
    slug: "new-balance",
    name: "New Balance",
    retailers: ["new_balance"],
    network: "impact",
    programStatus: "joinable",
    category: "Footwear",
    tagline: "Premium athletic shoes — the outlet does the discounting so the main line doesn't have to.",
    about: [
      "New Balance rarely discounts its hero lines on the main site — the 990s, Fresh Foam X flagships, and Made in USA/UK models hold price. The real markdown channel is Joe's New Balance Outlet, the brand's own clearance arm, which runs daily deals and rotating 30-50% cuts on prior-season styles, plus kids' and apparel clearance that mainstream retail never matches.",
      "On the main site, savings come from three places: seasonal events (end-of-season, Black Friday, semi-annual sales that take 25-40% off select styles), the NB Rewards program (free — points on purchases plus member-only offers), and standing discounts for verified students and military. Free-shipping thresholds are worth hitting rather than paying freight on a single pair.",
      "The lineup worth understanding: current-season flagships almost never see real discounts, but prior-generation models drop hard when successors launch — a last-gen 1080 or 880 at 40% off is most of the shoe at half the price. Widths are NB's differentiator — the same model in 2E/4E is the reason to buy direct rather than third-party.",
    ],
    tips: [
      "Joe's New Balance Outlet is the brand's own clearance channel — deeper cuts than the main site ever runs.",
      "Prior-generation flagships drop when successors launch — last-gen at 40% off beats current-gen marginal gains.",
      "Verified students and military get standing discounts — verify once and it applies at checkout.",
      "Widths (2E/4E) are the reason to buy direct — third-party retailers carry medium widths only.",
    ],
    faqs: [
      {
        q: "Does New Balance have sales?",
        a: "Yes — seasonal events take 25-40% off select styles, but the everyday markdown channel is Joe's New Balance Outlet, the brand's clearance site with daily rotating deals.",
      },
      {
        q: "Does New Balance offer a student or military discount?",
        a: "Yes — verified students and military members get standing discounts through the brand's verification program; enroll once and it applies at checkout.",
      },
      {
        q: "When do New Balance shoes go on clearance?",
        a: "When successor models launch — prior-generation flagship lines get marked down on the main site and pushed to the outlet, typically in the 30-50% range.",
      },
    ],
  },

  dicks: {
    slug: "dicks",
    name: "Dick's Sporting Goods",
    retailers: ["dicks", "dick's"],
    network: "impact",
    programStatus: "joinable",
    category: "Sporting Goods",
    tagline: "Weekly ads, deep clearance, and a price-match policy most shoppers never invoke.",
    about: [
      "Dick's Sporting Goods runs one of the more predictable deal cycles in retail: a weekly ad with category-wide promos, an aggressive clearance section that clears seasonal inventory hard, and tent-pole events (semi-annual clearance, Black Friday, back-to-school) where the deepest cuts land. ScoreCard — the free rewards program — earns points per dollar and periodically issues $10-style rewards on qualifying purchases.",
      "The underused lever is the Best Price Guarantee: Dick's price-matches identical items against a list of named competitors at checkout. On big-ticket items — treadmills, golf clubs, kayaks — a competitor's lower advertised price can be matched in-cart or in-store, which beats waiting for Dick's own sale cycle. Exclusions apply (marketplace sellers, clearance), so it's worth checking eligibility on the product page.",
      "Clearance deserves separate attention: Dick's marks seasonal categories down steeply at season-end — winter gear in February, summer/patio in August, team sports equipment after seasons close. Fan apparel and licensed gear see the fastest markdowns because inventory is season-bound; curbside pickup often works on clearance where shipping doesn't.",
    ],
    tips: [
      "Invoke the Best Price Guarantee on big-ticket items — a competitor's advertised price gets matched at checkout.",
      "ScoreCard is free and stacks with sale prices — join before buying, not after.",
      "Season-end clearance hits 50-70% — winter gear in Feb, summer gear in Aug, sports equipment post-season.",
      "Weekly ad promos are category-wide — check which categories are featured before paying full price elsewhere.",
    ],
    faqs: [
      {
        q: "Does Dick's price match?",
        a: "Yes — the Best Price Guarantee matches identical items from a published list of competitors, excluding marketplace sellers and clearance. Ask at checkout or apply in-cart where eligible.",
      },
      {
        q: "Is ScoreCard free?",
        a: "Yes — free to join, earns points per dollar that convert to rewards, and members get periodic bonus-point events and member-only offers.",
      },
      {
        q: "When is Dick's clearance deepest?",
        a: "Season boundaries — winter sports gear in late February, summer/patio in August, and licensed team gear after seasons end. The semi-annual clearance events are the biggest single markdowns.",
      },
    ],
  },

  ulta: {
    slug: "ulta",
    name: "Ulta Beauty",
    retailers: ["ulta"],
    network: "impact",
    programStatus: "joinable",
    category: "Beauty",
    tagline: "Points economics and twice-a-year sale events — the promo code is not the game here.",
    about: [
      "Ulta Beauty's savings system is rewards-driven rather than code-driven. The famous $3.50-off-$15 coupon applies to non-prestige brands and runs almost constantly — but prestige cosmetics and fragrance are excluded from nearly every percent-off promo. The real money is in Ultamate Rewards: free points-per-dollar that convert to dollars-off at a sliding rate, with bonus-point multipliers on specific brands and categories every week.",
      "The two events that matter are 21 Days of Beauty (runs twice a year — spring and fall — with rotating daily deals at up to 50% off genuine prestige products) and the Gorgeous Hair / skincare events that follow a similar daily-deal format. These are the rare windows where prestige brands discount at all — the daily rotation rewards checking the calendar and buying on the right day.",
      "Gift-with-purchase offers are the third layer: brand-funded gift sets attach automatically at qualifying spend thresholds and regularly exceed $20-40 in value. Between GWP value, rewards points, and the standing non-prestige coupon, the effective discount on a well-timed Ulta order is larger than any single code suggests.",
    ],
    tips: [
      "The $3.50-off-$15 coupon excludes prestige — check the eligibility list before planning around it.",
      "21 Days of Beauty (spring + fall) is the only reliable 50%-off window on prestige — buy on the specific day your brand rotates through.",
      "Stack the layers: weekly brand point-multipliers + GWP threshold + rewards redemption on one order.",
      "Points convert to dollars at a better rate at higher tiers — redeem 2,000+ at once rather than 100s at a time.",
    ],
    faqs: [
      {
        q: "Do Ulta coupons work on prestige brands?",
        a: "Almost never — the standing coupon and most percent-off promos exclude prestige cosmetics and fragrance. Prestige discounts come through the 21 Days of Beauty daily events and GWP offers instead.",
      },
      {
        q: "When is Ulta's 21 Days of Beauty?",
        a: "Twice yearly — typically March/April and September. Each day features different products at up to 50% off; the calendar publishes in advance.",
      },
      {
        q: "Is Ultamate Rewards free?",
        a: "Yes — free to join. Points convert to dollars-off, and redemption value improves at higher point tiers, so hoarding points beats small redemptions.",
      },
    ],
  },

  basspro: {
    slug: "basspro",
    name: "Bass Pro Shops",
    retailers: ["basspro", "bass_pro", "cabelas"],
    network: "impact",
    programStatus: "joinable",
    category: "Outdoor",
    tagline: "Bargain Cave clearance and season-classic events — the outdoor giant's two discount channels.",
    about: [
      "Bass Pro Shops (which includes Cabela's after the merger) discounts through two distinct channels. The Bargain Cave — the clearance section online and in-store — carries rotating markdowns on apparel, footwear, tackle, and seasonal gear, refreshed constantly and deepest at season transitions. The second channel is the named event calendar: the Spring Fishing Classic, Fall Hunting Classic, and holiday sales are recurring promotions where category-wide deals run for weeks.",
      "The CLUB card is the rewards layer — free to join, earns points on purchases, and members get periodic exclusive offers. Bass Pro also runs a standing discount program for military, veterans, and first responders — verify eligibility once and the discount applies going forward. Price matching against identical items at named competitors is honored, which matters most on firearms, optics, and electronics where pricing is comparable across retailers.",
      "Where the real value hides: ammo and consumables promos (bulk-buy pricing events), prior-year model markdowns on big-ticket items like fish finders and trolling motors when new lines ship, and the end-of-season apparel clearance where quality workwear and outerwear lands at 40-60% off.",
    ],
    tips: [
      "The Bargain Cave is the permanent clearance channel — check it before the main catalog, especially at season transitions.",
      "Named classics (Spring Fishing, Fall Hunting) are when category-wide deals stack — timing a big purchase to the event beats random timing.",
      "Military/veteran/first-responder discount is standing — verify once, applies every order.",
      "Prior-year fish finder and trolling-motor models drop hard when new lines release — the tech delta is usually small.",
    ],
    faqs: [
      {
        q: "Does Bass Pro have sales?",
        a: "Yes — through the Bargain Cave clearance section year-round, plus recurring named events (Spring Fishing Classic, Fall Hunting Classic, holiday sales) with category-wide promos.",
      },
      {
        q: "Does Bass Pro offer a military discount?",
        a: "Yes — a standing discount program for military, veterans, and first responders. Verify eligibility once and it applies to future orders.",
      },
      {
        q: "Is Bass Pro and Cabela's the same company?",
        a: "Yes — Bass Pro acquired Cabela's in 2017. The catalogs, rewards, and clearance channels are effectively shared; checking both storefronts for the same item is worth it.",
      },
    ],
  },

  temu: {
    slug: "temu",
    name: "Temu",
    retailers: ["temu"],
    network: "own",
    programStatus: "joinable",
    category: "Marketplace",
    tagline: "The everything-cheap marketplace — the coupon layer is where the real math is.",
    about: [
      "Temu's prices look like deals by default — the marketplace model sources factory-direct goods at prices that make Amazon look expensive. The actual savings mechanics sit on top of the base price: rotating coupon bundles for new and returning users, category flash sales, free-shipping thresholds, and a price-adjustment window if an item drops shortly after you buy.",
      "The structure rewards patience over impulse. Coupon offers are personalized and time-boxed — opening the app or site frequently surfaces different bundle offers, and cart items left sitting often trigger targeted discounts. The flash-sale and clearance sections cycle fast, and the deepest absolute prices tend to be on unbranded goods in categories where brand premium doesn't exist anyway — cables, organizers, kitchen tools, craft supplies.",
      "The honest caveats: unbranded goods vary in quality (reviews and photo reviews are the filter), shipping is slower than domestic retail (typically 6-12 days), and clothing sizing runs inconsistent between sellers. For categories where a brand name adds nothing, Temu's floor pricing plus coupon layer is the cheapest legitimate option running.",
    ],
    tips: [
      "Let items sit in your cart — targeted coupons for abandoned carts are a documented pattern.",
      "Sort by review count and read photo reviews — quality variance is the real cost on unbranded goods.",
      "Check the price-adjustment window — if your item drops shortly after purchase, claim the difference.",
      "Coupon bundles split across orders — read whether the discount applies to this order or future ones.",
    ],
    faqs: [
      {
        q: "Is Temu legit?",
        a: "Yes — it's a real marketplace (a PDD Holdings company) with buyer-protection policies. The genuine caveats are quality variance on unbranded goods and slower shipping than domestic retailers.",
      },
      {
        q: "Why is Temu so cheap?",
        a: "Factory-direct sourcing removes the middlemen — most goods ship from manufacturers at prices close to wholesale. The coupon and flash-sale layers discount on top of that base.",
      },
      {
        q: "Does Temu do price adjustments?",
        a: "Yes — if an item's price drops within a window after purchase, the difference can be claimed back through the order page.",
      },
    ],
  },

  underarmour: {
    slug: "underarmour",
    name: "Under Armour",
    retailers: ["underarmour", "under_armour"],
    network: "awin",
    programStatus: "joinable",
    category: "Athletic Apparel",
    tagline: "The Outlet section plus a standing 20% for students, military, and first responders.",
    about: [
      "Under Armour's discount structure has two reliable pillars. The UA Outlet section runs permanently with rotating markdowns — apparel, footwear, and gear at 30-50% off, refreshed weekly and deepest on prior-season colors and sizes. On top of that, UA maintains one of the more generous standing discounts in athletic retail: verified military members, first responders, teachers, and students get a consistent percentage off every order.",
      "Semi-annual events are the third layer — the End-of-Season sales and holiday events take an extra percentage off already-discounted outlet items, which is where 60-70% total markdowns appear. UA's promo codes, when they run, typically exclude new releases and often exclude outlet items too — the standing discount and outlet prices are the dependable plays.",
      "Worth knowing: UA's sizing runs athletic-cut (fitted), outlet stock on popular sizes moves fast, and the brand's higher-tech lines (HOVR footwear, ColdGear/RUSH apparel) see proportionally better markdowns than basics because they start from a higher list price.",
    ],
    tips: [
      "The Outlet section is permanent — never buy last-season's styles at mainline price.",
      "Military, first responders, teachers, and students get a standing discount — verify once via the ID program and it applies every order.",
      "Semi-annual extra-off-outlet events are where 60-70% total markdowns happen — the deepest real prices UA offers.",
      "Popular sizes in the Outlet move fast — if your size is there at a real markdown, it won't be next week.",
    ],
    faqs: [
      {
        q: "Does Under Armour have a military or student discount?",
        a: "Yes — a standing discount for verified military, first responders, teachers, and students. Verify once through the ID verification program and it applies to every order.",
      },
      {
        q: "What's the UA Outlet?",
        a: "Under Armour's permanent clearance section — prior-season apparel, footwear, and gear at 30-50% off, with extra-percentage-off events on top during semi-annual sales.",
      },
      {
        q: "Do Under Armour promo codes work on Outlet items?",
        a: "Usually not — most codes exclude outlet and new-release items. The reliable stack is outlet price plus the standing eligibility discount.",
      },
    ],
  },

  chewy: {
    slug: "chewy",
    name: "Chewy",
    retailers: ["chewy"],
    network: "cj",
    programStatus: "joinable",
    category: "Pet Supplies",
    tagline: "Autoship is the discount — 35% off the first order, then set-and-forget savings.",
    about: [
      "Chewy's pricing is built around Autoship: first-time Autoship orders take a substantial discount (typically 35% off, capped at a per-order maximum), then recurring deliveries earn a smaller ongoing discount — usually 5-10% depending on brand participation. For anything a pet consumes on a schedule — food, litter, treats — Autoship isn't optional, it's the base price math.",
      "Beyond Autoship, the deal surface is Chewy's Today's Deals page (daily rotating markdowns across food, toys, and supplies), brand-week promos where specific brands discount site-wide, and pharmacy coupons that take meaningful percentages off prescription meds — a category where Chewy's pricing regularly beats vet-office dispensing.",
      "The comparison that matters is delivered-price-per-unit against Amazon and the grocery channel. Chewy wins most often on the heavy consumables where shipping cost is baked in — 40lb bags of food and litter ship free over the threshold, which is where marketplace resellers can't compete on landed price.",
    ],
    tips: [
      "Autoship's first-order discount is the biggest single saving — use it on the largest qualifying order, not a test purchase.",
      "Autoship is fully controllable — adjust, skip, or cancel anytime, so the recurring discount doesn't require commitment.",
      "Today's Deals rotates daily — check it before routine orders for opportunistic stock-ups.",
      "Pharmacy coupons on prescription meds regularly beat vet-office pricing — compare the delivered price.",
    ],
    faqs: [
      {
        q: "How does Chewy Autoship work?",
        a: "Schedule recurring deliveries of consumables and get a discount — typically 35% off the first order then a smaller ongoing discount. Fully adjustable: change frequency, skip, or cancel anytime.",
      },
      {
        q: "Is Chewy cheaper than Amazon for pet supplies?",
        a: "Usually on heavy consumables — Autoship discounts plus free shipping over the threshold make delivered price-per-unit on food and litter hard to beat. Compare unit prices on toys and accessories.",
      },
      {
        q: "Does Chewy have sales?",
        a: "Yes — the Today's Deals page rotates daily markdowns, brand-week promos discount specific lines, and pharmacy coupons take percentages off prescriptions.",
      },
    ],
  },

  gamestop: {
    slug: "gamestop",
    name: "GameStop",
    retailers: ["gamestop"],
    network: "impact",
    programStatus: "joinable",
    category: "Video Games",
    tagline: "Pre-owned math and Pro rewards — the deal surface most people see is the wrong one.",
    about: [
      "GameStop's real deal channel isn't the new-game shelf — it's the pre-owned catalog and the recurring promotions built around it. Buy-2-get-1-free events on pre-owned games run regularly and represent the deepest effective discount in gaming retail; combined with PowerUp Rewards Pro ($25/year — monthly $5 reward certificate plus extra trade credit), the per-game math on the pre-owned section routinely beats every digital storefront on physical releases.",
      "The Pro membership math is worth doing before dismissing it: $5/month in reward certificates is $60/year against the $25 membership fee, before counting the trade-in bonus and Pro-day exclusive pricing. It's a subscription that pays for itself if you buy even occasionally — the catch is that the certificates expire monthly, so it rewards regular shoppers and punishes set-and-forget members.",
      "Clearance is the third channel: collectibles, apparel, and accessories clear steeply at season end, and retro/collectible pricing on the site sometimes undercuts the secondary market on restocks. New-game deals follow publisher-driven promos — the same sale hits everywhere at once, so GameStop's edge is the Pro-certificate stack on top of the shared sale price.",
    ],
    tips: [
      "B2G1-free pre-owned events are the deepest game discount available — wait for them on multi-game purchases.",
      "Pro pays for itself in certificates alone ($60/yr vs $25) — but they expire monthly, so it only rewards regular use.",
      "Stack Pro certificates on top of shared publisher sales — the edge is the certificate, not the sale.",
      "Collectibles and apparel clearance hits steep markdowns at season end — good gift-hunting ground.",
    ],
    faqs: [
      {
        q: "Is GameStop Pro worth it?",
        a: "If you buy monthly, yes — $5/month in certificates ($60/year) against a $25 fee, plus trade-in bonuses and Pro-day pricing. The certificates expire monthly, so occasional buyers get less value.",
      },
      {
        q: "When does GameStop run buy-2-get-1 free?",
        a: "Regularly on pre-owned games — the event recurs multiple times per year and is the single deepest effective discount on physical games.",
      },
      {
        q: "Are GameStop's new-game prices competitive?",
        a: "New-game discounts are publisher-driven — the same sale hits all retailers simultaneously. GameStop's edge is stacking Pro certificates and trade credit on top of the shared sale price.",
      },
    ],
  },

  oneplus: {
    slug: "oneplus",
    name: "OnePlus",
    retailers: ["oneplus_fr"],
    network: "impact",
    programStatus: "joined",
    category: "Smartphones",
    tagline: "Flagship specs at mid-range prices — the discount cadence is the whole game.",
    about: [
      "OnePlus built its reputation on undercutting flagship pricing, and its deal mechanics reflect that positioning: the brand discounts aggressively and often, rather than holding list prices and running occasional sales. New phone launches typically bring a launch-window bundle (free earbuds, trade-in bonuses, or instant discounts on storage upgrades), and the previous generation drops meaningfully within weeks of a successor appearing. If you want a OnePlus device, the only wrong time to buy is the quiet stretch between a price drop announcement and the next model launch.",
      "The OnePlus Store runs its own promotional calendar distinct from carriers and Amazon. Student and education discounts stack with some promotions, referral and newsletter discounts take a flat percentage off accessories, and the trade-in program inflates credit values during launch windows — an older phone can be worth substantially more toward a new model during the first two weeks of availability than it is a month later. Refurbished and open-box sections of the store carry steeper markdowns with the same warranty terms on many items.",
      "Accessories are where the everyday deals live: cases, chargers, and earbuds rotate through bundle pricing and percentage-off promos that don't require buying a phone at all. The Buds line in particular gets bundled into phone promotions at effectively deep discounts — buying the phone and buds together during a launch promo is usually cheaper than buying either separately afterward.",
    ],
    tips: [
      "Launch windows are the best time to buy — bundles and inflated trade-in credits rarely come back at the same level.",
      "Previous-generation flagships drop fast after a new model launches — last year's Pro model is often the best value in the catalog.",
      "Trade-in values are inflated during launch promos; check your phone's credit before and during a launch window.",
      "The refurbished/open-box section carries meaningful markdowns — check warranty terms on the listing before assuming it differs from new.",
    ],
    faqs: [
      {
        q: "When do OnePlus phones go on sale?",
        a: "The steepest deals cluster around new launches (bundles + inflated trade-in credit) and major sale events like Black Friday. The previous generation also drops permanently once a successor ships.",
      },
      {
        q: "Is the OnePlus trade-in program worth it?",
        a: "During launch windows, yes — trade-in credit is inflated for the first couple of weeks a new model is available. Outside those windows, compare the credit against selling the device yourself.",
      },
      {
        q: "Does OnePlus offer student discounts?",
        a: "Yes — an education discount is available with verification, and it stacks with some store promotions. Check whether your specific promotion allows stacking at checkout.",
      },
    ],
  },

  international_open_academy: {
    slug: "international-open-academy",
    name: "International Open Academy",
    retailers: ["international_open_academy"],
    network: "impact",
    programStatus: "joined",
    category: "Online Courses",
    tagline: "Accredited courses at a fraction of list — the perpetual-sale model explained.",
    about: [
      "International Open Academy sells self-paced online courses across vocational and hobbyist categories — everything from TEFL certification and sign language to dog training, makeup artistry, and smart-home budgeting. The catalog is accredited through ICOES and CPD, and certificates are issued on completion. The important thing to understand about IOA pricing is that the store runs a perpetual-sale model: courses carry high list prices but are effectively always discounted, so the headline 'sale' percentage is less meaningful than the actual checkout price.",
      "The real deal mechanics are in memberships and bundles. A membership unlocks the entire course library for a flat subscription, which beats buying individually if you plan to take more than two or three courses in a year. Bundle deals group related courses (e.g. a full beauty or pet-care track) at a price below buying them separately. Occasional free-course promotions exist as lead magnets — worth grabbing since they carry the same accreditation as paid courses.",
      "Because the courses are digital, comparison shopping is mostly about price versus accreditation: a cheaper unaccredited course elsewhere may cost less but carry less weight professionally. For TEFL specifically — one of IOA's most popular categories — the accreditation status matters to employers, so verify what the specific course carries before comparing on price alone.",
    ],
    tips: [
      "List prices are inflated by design — judge deals by the actual checkout price, not the advertised percentage off.",
      "The membership pays for itself if you take more than two or three courses in a year — it unlocks the whole library.",
      "Free-course promotions appear regularly and carry the same accreditation as paid ones — grab them when they appear.",
      "For vocational courses like TEFL, verify the accreditation (ICOES/CPD) on the specific course page before comparing prices elsewhere.",
    ],
    faqs: [
      {
        q: "Are International Open Academy courses accredited?",
        a: "Yes — courses carry ICOES and CPD accreditation with certificates issued on completion. For professionally-sensitive categories like TEFL, verify the accreditation listed on the individual course page.",
      },
      {
        q: "Is the IOA membership worth it?",
        a: "If you plan to take more than two or three courses in a year, the flat subscription for full library access is cheaper than buying courses individually. Casual single-course buyers are better off waiting for a sale price.",
      },
      {
        q: "Are IOA courses really always on sale?",
        a: "Effectively yes — the store runs a perpetual-sale model where high list prices are permanently discounted. Compare the checkout price against other providers rather than trusting the advertised discount percentage.",
      },
    ],
  },

  hp: {
    slug: "hp",
    name: "HP",
    retailers: ["hp"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "Stack the coupon on the configurator — HP's own store beats retail more often than you'd think.",
    about: [
      "HP.com's store behaves differently from retail: configuration-level discounts and stackable coupon codes mean the direct channel frequently beats Amazon and Best Buy on identical hardware. The weekly deals page rotates meaningful markdowns on laptops and desktops, but the deeper play is combining a site-wide percentage coupon with an already-discounted configuration — HP historically allows coupon stacking on many sale prices, which is how the 30-40% effective discounts happen.",
      "The HP Rewards program and the newsletter signup discount are free money on top: the newsletter code (typically a flat percentage off) works on most items, and Rewards earns points redeemable against future purchases. Business shoppers should look at the HP Business store separately — volume pricing and different coupon pools apply, and the business side sometimes carries the same chassis with different warranty terms for less.",
      "Refurbished is the third channel worth knowing: HP's official refurb outlet sells returned and overstocked units with warranty coverage at substantial markdowns. For printers specifically, the deal question is usually about ink economics — Instant Ink subscription pricing changes the total-cost math enough that a cheaper printer with Instant Ink can undercut a more efficient one bought outright, depending on your print volume.",
    ],
    tips: [
      "Check whether a site-wide coupon stacks on already-discounted configurations — HP allows stacking more often than most stores.",
      "The newsletter signup discount is a flat percentage off most items — grab it before any purchase.",
      "Compare the HP Business store on the same model — different pricing and coupons apply, sometimes cheaper with better warranty terms.",
      "For printers, run the Instant Ink math before comparing sticker prices — subscription ink changes the total cost of ownership substantially.",
    ],
    faqs: [
      {
        q: "Do HP coupon codes stack with sale prices?",
        a: "Often yes — HP historically allows site-wide percentage coupons to stack on many already-discounted configurations, which produces the deepest effective discounts. Test the code at checkout; exclusions are listed per promotion.",
      },
      {
        q: "Is buying direct from HP.com cheaper than retail?",
        a: "Frequently — configurator discounts plus stackable coupons often beat Amazon and Best Buy on identical models, especially during sale events. Compare the final checkout price including any coupon.",
      },
      {
        q: "Are HP refurbished products worth buying?",
        a: "The official refurb outlet sells returns and overstock with warranty at solid markdowns — one of the safer refurbished channels since it's manufacturer-direct.",
      },
    ],
  },

  lg: {
    slug: "lg",
    name: "LG",
    retailers: ["lg"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics & Appliances",
    tagline: "Appliance bundles and open-box TVs — where the real LG discounts hide.",
    about: [
      "LG sells two very different product lines with different deal mechanics. On the appliance side, the deepest discounts come from bundle promotions — buy a kitchen suite (refrigerator + range + dishwasher) and the per-unit effective price drops well below what any single-item sale achieves. Promotional periods around holidays and model-year changeovers are when bundle pricing peaks. On the TV and electronics side, LG's own store runs open-box and refurbished sections that discount OLED models meaningfully below retail while carrying warranty coverage.",
      "Price protection is a quiet advantage of buying direct: LG's store has historically offered price-match policies on its own site during return windows, so buying just before a sale event isn't necessarily money lost. The membership/email discount programs add a percentage on top of many promotions. For large appliances, the installed-price comparison matters — free delivery and haul-away promotions change the total math against big-box competitors whose sticker price looks lower until delivery fees appear.",
      "Model-year timing is the pattern worth learning: TVs and appliances both refresh on annual cycles, and last year's model with a real discount frequently outperforms the new model at full price on a specs-per-dollar basis. LG OLED TVs in particular hold their quality across generations — a discounted prior-year OLED is a better buy for most people than a new mid-range LED at the same price.",
    ],
    tips: [
      "Appliance bundles are where the real discounts live — kitchen-suite promos beat any single-item sale.",
      "Check the open-box/refurbished section for OLED TVs — meaningful markdowns with warranty coverage.",
      "Time purchases to model-year changeovers — last year's OLED or appliance at a discount usually beats the new mid-tier at full price.",
      "Include delivery and haul-away promotions in the comparison — free-installation offers change the real price against big-box sticker prices.",
    ],
    faqs: [
      {
        q: "When is the best time to buy an LG appliance?",
        a: "Holiday promo periods and model-year changeovers — that's when bundle pricing (multi-appliance suites) delivers the deepest per-unit discounts. Check for free delivery and haul-away offers too.",
      },
      {
        q: "Is the LG open-box section legit?",
        a: "Yes — it's manufacturer-direct refurbished and open-box inventory with warranty coverage. OLED TVs are the standout category for markdowns.",
      },
      {
        q: "Should I buy last year's LG TV model?",
        a: "Usually yes for OLED — picture quality holds across generations, so a discounted prior-year model often outperforms a new mid-range LED at the same price.",
      },
    ],
  },

  sony: {
    slug: "sony",
    name: "Sony",
    retailers: ["sony"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics",
    tagline: "Premium pricing, predictable sales — PlayStation and Alpha gear follow a rhythm.",
    about: [
      "Sony holds premium pricing longer than most electronics brands, but its discount calendar is predictable. The major sale events — Black Friday, the summer Days of Play promotion for PlayStation hardware and games, and model-year transitions for TVs and cameras — account for most of the real markdowns. Between events, Sony's direct store runs open-box and refurbished sections that quietly undercut list pricing on headphones, cameras, and displays.",
      "PlayStation hardware deals are rare but the ecosystem deals are constant: PlayStation Plus subscriptions get discounted during Days of Play and Black Friday, first-party game prices drop on predictable schedules, and the 'Player's Choice'-style value lines put older flagship titles at permanent lower price points. For console buyers, bundles during launch windows of new hardware revisions are where value hides — the bundle game or subscription is effectively free relative to the standalone console price.",
      "On the camera side, Sony's Alpha line follows the classic body-cycle pattern: bodies discount meaningfully when a successor is announced, while lenses hold value far longer. Buying a just-superseded camera body at clearance is one of the best value plays in enthusiast photography — the generational improvements are real but incremental, while the price drop is immediate. Open-box Alpha gear with warranty is worth checking before buying new at full price.",
    ],
    tips: [
      "Days of Play and Black Friday are when PlayStation subscriptions and hardware get their real discounts — time the annual sub renewal.",
      "Camera bodies drop hard when successors launch — the just-superseded Alpha body at clearance is a classic value play.",
      "Lenses hold value; bodies depreciate — spend the deal-hunting effort on bodies and buy lenses at market price.",
      "Sony's open-box section discounts headphones and cameras with warranty — check it before paying full price.",
    ],
    faqs: [
      {
        q: "When does PlayStation gear go on sale?",
        a: "Days of Play (summer) and Black Friday are the two reliable windows for console bundles, PS Plus subscription discounts, and first-party game markdowns.",
      },
      {
        q: "Is it worth buying a superseded Sony camera body?",
        a: "Yes — bodies drop significantly when a successor is announced while generational improvements are incremental. Lenses hold value much longer, so clearance bodies are the smart money.",
      },
      {
        q: "Does Sony sell refurbished gear directly?",
        a: "Yes — Sony's store has open-box and refurbished sections with warranty coverage, often undercutting list prices on headphones, cameras, and displays.",
      },
    ],
  },

  asus: {
    slug: "asus",
    name: "ASUS",
    retailers: ["asus"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers & Components",
    tagline: "ROG premium vs Vivobook value — two different deal games in one brand.",
    about: [
      "ASUS sells across a wide price spread, and the deal strategy differs by line. ROG (Republic of Gamers) laptops and components carry premium pricing that discounts mainly during major sale events and model refreshes — the enthusiast lines hold value longer because the buyer base is less price-sensitive. The mainstream Vivobook and Zenbook lines follow normal retail discount cycles, with frequent promo pricing at Amazon and Best Buy that's often deeper than on ASUS's own store.",
      "The ASUS store itself runs rotating promotions with coupon codes, student discounts, and a refurbished outlet. Bundle mechanics matter on the component side: motherboards, GPUs, and peripherals are frequently bundled with games or other hardware, and the effective value depends on whether you'd buy the bundled item anyway. Rebates still exist on some ASUS products — worth filing, since the rebate is often the difference between ASUS pricing and a competitor's lower sticker.",
      "For components specifically, generation transitions are the discount trigger: when a new socket or chipset generation arrives, the previous generation's motherboards and GPUs clear at real markdowns. Timing a build around those transitions — buying last-gen-but-still-excellent hardware — is the highest-value play in the component market, and ASUS participates fully in those clearance cycles.",
    ],
    tips: [
      "ROG lines hold value — real discounts mostly arrive at major sale events and model refreshes.",
      "Vivobook/Zenbook deals are often deeper at Amazon and Best Buy than on ASUS's own store — cross-check before buying direct.",
      "Generation transitions trigger real component clearance — last-gen motherboards and GPUs are the highest-value play.",
      "Mail-in rebates still appear on ASUS components — factor them into the price comparison and file them on time.",
    ],
    faqs: [
      {
        q: "When do ASUS ROG laptops go on sale?",
        a: "Major sale events (Black Friday, back-to-school) and model refreshes are when the ROG premium lines see real markdowns — between events, pricing stays close to list.",
      },
      {
        q: "Is the ASUS store cheaper than Amazon for laptops?",
        a: "It depends on the line — the ASUS store has exclusive configs, student discounts, and refurbs, but mainstream Vivobook/Zenbook promos are frequently deeper at Amazon and Best Buy.",
      },
      {
        q: "When do ASUS components get discounted?",
        a: "Generation transitions — when a new socket or chipset launches, the previous generation clears at real markdowns. Rebates on select components add further effective discounts.",
      },
    ],
  },

  acer: {
    slug: "acer",
    name: "Acer",
    retailers: ["acer"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "The budget-laptop specialist — its deals are about timing, not stacking.",
    about: [
      "Acer's position in the market is price aggressiveness: the Aspire and Swift lines are engineered to hit specific price points, and the Predator/Nitro gaming lines undercut ROG and Alienware equivalents on paper specs. Because Acer already prices low, its deal dynamics differ from premium brands — the discounts are less about stackable coupons and more about catching the frequent, shallow promo cycles at the right moment. Retail channels (Amazon, Walmart, Best Buy) run Acer promos constantly, and the Acer store's own sale events compete on the same SKUs.",
      "Chromebooks are Acer's standout category for deal hunters: the specs-per-dollar on Acer Chromebooks during promo periods is consistently among the best in the category, and education-season sales (back-to-school) push them lower. On the gaming side, Nitro laptops at promo pricing frequently hit price points that competitors can't match at the same GPU tier — the trade-offs are in build quality and thermals, which is worth knowing but doesn't invalidate the value proposition for most buyers.",
      "The Acer store runs an outlet section with refurbished and clearance units at deeper markdowns, plus warranty and accidental-damage promotions that occasionally get bundled free during sale events — a real value add worth watching for since it's otherwise a paid extra. Extended-warranty promos bundled at checkout are the closest thing to hidden value in the Acer store.",
    ],
    tips: [
      "Acer already prices low — watch for promo cycles rather than trying to stack discounts.",
      "Chromebooks during back-to-school season deliver the best specs-per-dollar in the category.",
      "Nitro gaming laptops hit GPU-tier price points competitors can't match — accept the build-quality trade-off knowingly.",
      "Watch the Acer outlet and bundled warranty promos — free accidental-damage coverage during sales is real hidden value.",
    ],
    faqs: [
      {
        q: "Are Acer laptops good value?",
        a: "Yes at their price points — Acer targets specs-per-dollar leadership, especially in Chromebooks and Nitro gaming laptops. The trade-offs are build quality and thermals versus premium brands, not raw performance per dollar.",
      },
      {
        q: "When do Acer deals run?",
        a: "Constantly — shallow promo cycles at Amazon, Walmart, and Best Buy rotate through Acer SKUs, with deeper discounts during back-to-school and Black Friday. The Acer outlet adds refurbished/clearance markdowns year-round.",
      },
      {
        q: "Is Acer Predator or Nitro better for value?",
        a: "Nitro is the value line — it hits lower price points at the same GPU tier as competitors. Predator is the premium tier; buy it on sale events rather than expecting everyday value pricing.",
      },
    ],
  },

  apple: {
    slug: "apple",
    name: "Apple",
    retailers: ["apple"],
    network: "none",
    programStatus: "none",
    category: "Electronics",
    tagline: "Apple almost never discounts — but resellers do. Here's how to actually pay less.",
    about: [
      "The first thing to know about Apple deals: Apple itself essentially never discounts. The Apple Store holds list prices with religious discipline, and the closest thing to a sale is the annual Black Friday gift-card promotion (buy a device, get a modest Apple gift card) and the back-to-school education bundle (typically a gift card or AirPods with a Mac/iPad purchase). If you're waiting for apple.com to run a real sale, you'll wait forever — the deals live at authorized resellers.",
      "Authorized resellers — Amazon, Best Buy, B&H, Adorama, Walmart, Costco — are where real Apple discounts happen. MacBooks and iPads routinely run meaningful markdowns at these retailers, especially on just-superseded models. Costco's member pricing and extended-return-policy sweeten the deal further. The pattern to exploit: when Apple announces a new model, resellers clear the previous generation aggressively — that's the single best window to buy Apple hardware below list, often with the same warranty coverage.",
      "Apple's own refurbished store is the exception to the no-discount rule and it's excellent: certified refurbished Macs, iPads, and iPhones carry the same one-year warranty and are eligible for AppleCare, at real markdowns versus new. For most buyers the refurbished store beats paying list — the units are returns and overstock reconditioned to new condition standards. The other direct lever is education pricing: students, parents of students, and educators get a standing discount on Macs and iPads year-round, stackable with the back-to-school promo.",
    ],
    tips: [
      "Ignore apple.com for deals — authorized resellers (Amazon, Best Buy, Costco, B&H) carry all the real discounts.",
      "New-model launch = previous-generation clearance at resellers — the single best Apple buying window.",
      "Apple's certified refurbished store carries the same warranty as new at real markdowns — the only direct discount channel.",
      "Education pricing works year-round for students and educators and stacks with the back-to-school promo.",
    ],
    faqs: [
      {
        q: "Does Apple ever have sales?",
        a: "Almost never — the Apple Store holds list price except for the annual Black Friday gift-card promo and the back-to-school education bundle. Real discounts happen at authorized resellers and in Apple's certified refurbished store.",
      },
      {
        q: "Where are the best Apple deals?",
        a: "Amazon, Best Buy, B&H, Adorama, and Costco carry the real markdowns — especially on previous-generation models right after a new launch. Apple's own refurbished store is the only direct discount channel.",
      },
      {
        q: "Is Apple refurbished worth it?",
        a: "Yes — certified refurbished units carry the same one-year warranty and AppleCare eligibility as new, at meaningful markdowns. For most buyers it beats paying list price.",
      },
    ],
  },

  wayfair: {
    slug: "wayfair",
    name: "Wayfair",
    retailers: ["wayfair"],
    network: "impact",
    programStatus: "joinable",
    category: "Home & Furniture",
    tagline: "Way Day and the open-box outlet — furniture's perpetual-sale machine, decoded.",
    about: [
      "Wayfair runs a perpetual-sale model similar to online course providers: list prices are inflated reference points, and the site is effectively always running a promotion. That doesn't mean every price is good — it means you should judge Wayfair prices against competitors, not against the site's own strikethrough. The genuinely deal-worthy moments are Way Day (the brand's flagship sale event), end-of-season clearance, and the open-box section, where returned furniture sells at real markdowns.",
      "Wayfair's house brands are where the catalog's real value lives: the dozens of Wayfair-owned labels (Andover Mills, Mercury Row, Three Posts, etc.) are private-label furniture manufactured to hit price points, and their 'sale' prices are effectively the regular prices. The quality is reasonable for the price tier but not premium — set expectations accordingly. Filtering by review count and rating matters more here than on curated furniture sites because quality variance across the catalog is high.",
      "Delivery economics change the real price comparison: free-shipping thresholds, and the fact that large furniture ships via scheduled freight on bigger items, mean the sticker price isn't the comparison point — delivered price is. Wayfair Professional (free business account) unlocks additional pricing tiers for anyone who can qualify, and the rewards/credit-card program adds a percentage back on purchases.",
    ],
    tips: [
      "Judge Wayfair prices against competitors, not the strikethrough — the site is perpetually 'on sale' by design.",
      "Way Day and end-of-season clearance are the genuine deal events; open-box is the year-round sleeper channel.",
      "House brands are private-label price-point furniture — filter by reviews and rating since quality varies widely.",
      "Compare delivered price, not sticker — freight and shipping terms change the real cost on large items.",
    ],
    faqs: [
      {
        q: "Is Wayfair always on sale?",
        a: "Effectively yes — list prices are reference points and promotions run continuously. The real deal events are Way Day, seasonal clearance, and the open-box section; otherwise compare the checkout price against competitors.",
      },
      {
        q: "What is Way Day?",
        a: "Wayfair's flagship annual sale event — the deepest legitimate discounts of the year across the catalog, including premium brands that rarely discount otherwise.",
      },
      {
        q: "Is Wayfair furniture good quality?",
        a: "It varies widely — the catalog spans budget private-label to mid-range brands. Filter by review count and rating, and check dimensions carefully; value at the low end is real but it's price-tier furniture.",
      },
    ],
  },

  sephora: {
    slug: "sephora",
    name: "Sephora",
    retailers: ["sephora"],
    network: "impact",
    programStatus: "joinable",
    category: "Beauty",
    tagline: "The Savings Event is the real sale — everything else is points math.",
    about: [
      "Sephora's deal structure is unusually honest about its rhythm: the brand rarely discounts outside its two or three major annual Savings Events, when Beauty Insider members get tiered percentage discounts (the Rouge tier gets the highest). Almost everything else in the 'deals' space is value-set math — limited-edition kits and holiday sets that bundle full-size products at below the sum of their individual prices. Learning to spot genuine value sets versus repackaged samples is the core Sephora deal skill.",
      "The Beauty Insider program is the backbone: points accumulate per dollar and convert to rewards — deluxe samples or cash-value discounts at higher tiers. The point-multiplier events (2x-4x points on specific categories or brands) are effectively deferred discounts if you redeem strategically. Rouge-tier early access matters during Savings Events because popular sets sell out — shopping in the first hours of Rouge access is a real advantage, not a marketing gimmick.",
      "The sale section exists but it's mostly end-of-line shades and discontinued sets — worth a look but rarely the deepest value. Free-shipping thresholds and the generous sample-per-order policy (choose samples at checkout) add marginal value to every order. The honest summary: buy during Savings Events at your tier's discount, buy value sets when the math beats the individual prices, and let points accumulate for the multiplier windows.",
    ],
    tips: [
      "The Savings Events (spring and holiday) are the only real sales — plan major purchases around your Beauty Insider tier's discount window.",
      "Value sets beat individual prices when the math works — check the per-ounce cost against buying the products separately.",
      "Point-multiplier events are deferred discounts — shop during them and redeem strategically.",
      "Rouge early access matters on popular sets — they genuinely sell out before general access opens.",
    ],
    faqs: [
      {
        q: "When does Sephora have sales?",
        a: "Two to three major Beauty Insider Savings Events per year (spring and holiday are the big ones) with tiered discounts by membership level. Outside those, 'deals' are mostly value sets and the clearance section.",
      },
      {
        q: "Is Sephora Beauty Insider worth it?",
        a: "Yes — it's free and the points, birthday gift, and Savings Event tiered discounts are real value. The program rewards frequency; occasional shoppers still benefit from the sale-tier access.",
      },
      {
        q: "Are Sephora value sets actually a deal?",
        a: "When the math works — genuine value sets bundle full-size products below their combined individual prices. Check the per-ounce cost; some 'sets' are mostly deluxe samples repackaged.",
      },
    ],
  },

  petsmart: {
    slug: "petsmart",
    name: "PetSmart",
    retailers: ["petsmart"],
    network: "impact",
    programStatus: "joinable",
    category: "Pet Supplies",
    tagline: "Treats points and same-day pickup math — beating the sticker at the pet store.",
    about: [
      "PetSmart's deal architecture centers on the Treats rewards program: points per dollar, member-exclusive pricing on tagged items throughout the store, and periodic bonus-point events that effectively discount future purchases. The member prices are the first thing to notice — a non-trivial share of the store's everyday pricing is only available to Treats members, making the free account essentially mandatory for regular shoppers.",
      "Autoship and repeat-delivery promotions put PetSmart in competition with Chewy and Amazon on consumables: first-autoship discounts run deep (the promotional first-order percentage is the real draw), and the ongoing autoship discount plus Treats points can beat single-purchase pricing on food and litter. Buying online for in-store pickup adds periodic promo-code discounts — PetSmart runs 'buy online, pick up in store' percentage promos that don't apply to walk-in purchases.",
      "The clearance rhythm follows seasonality: holiday and seasonal items clear steeply after the event, and food approaching rotation dates gets marked down in-store. Services (grooming, training, boarding) run their own promotional calendar — bundled service packages and first-visit discounts are the standard deal format. For big consumable purchases, comparing PetSmart's autoship-plus-Treats math against Chewy's autoship discount is the honest way to pick between them.",
    ],
    tips: [
      "Treats membership is effectively mandatory — a large share of store pricing is member-only.",
      "First-autoship discounts are the deepest single deal — use them on your biggest consumable order.",
      "Buy-online-pickup-in-store promos discount orders that walk-in purchases can't get — check for codes before shopping in person.",
      "Compare autoship + Treats math against Chewy on recurring consumables — the winner varies by product.",
    ],
    faqs: [
      {
        q: "Is PetSmart Treats worth joining?",
        a: "Yes — it's free and a significant share of in-store pricing is member-only, plus points convert to discounts and services. Not joining means paying more on most trips.",
      },
      {
        q: "Is PetSmart or Chewy cheaper?",
        a: "It depends on the product — compare PetSmart's autoship + Treats points total against Chewy's autoship price on the specific items you buy. PetSmart adds same-day pickup as an advantage; Chewy often wins on shipped heavy consumables.",
      },
      {
        q: "Does PetSmart price match?",
        a: "PetSmart has historically matched select competitor prices including its own online pricing in-store — check current policy details at the register, and note that online-order pickup promos often beat the walk-in price anyway.",
      },
    ],
  },

  staples: {
    slug: "staples",
    name: "Staples",
    retailers: ["staples"],
    network: "impact",
    programStatus: "joinable",
    category: "Office Supplies",
    tagline: "Rewards, coupons, and the clearance corner — office supplies at real discounts.",
    about: [
      "Staples' deal mechanics are built on three pillars: Easy Rewards (points per dollar with member pricing), the constant rotation of category coupons, and the clearance section which clears deeper than most office retailers. The Easy Rewards program is the foundation — member pricing applies across the store and points convert to rewards certificates, making the free account the entry requirement for real pricing.",
      "Coupon culture is strong at Staples: weekly category coupons (percentage off tech accessories, dollars off furniture) rotate constantly and are the main lever on big-ticket purchases like chairs and monitors. Stacking rules are stricter than HP's but category coupons plus already-sale prices produce the good effective discounts. The 'buy online, pick up in store' channel occasionally carries exclusive promo codes worth checking before any in-store trip.",
      "Back-to-school season is Staples' Super Bowl — loss-leader pricing on supplies (paper, pens, folders at near-cost) draws volume, and it's the single best window for stocking up on basics. For furniture and tech, the clearance and refurbished sections carry deeper markdowns than the weekly sales. Ink and toner economics deserve their own comparison: Staples' private-label ink undercuts OEM cartridges substantially, and rewards sometimes apply to them — a real saving for regular printers.",
    ],
    tips: [
      "Easy Rewards is the entry requirement — member pricing and points certificates apply on top of everything else.",
      "Weekly category coupons are the lever on chairs, monitors, and furniture — check for an applicable code before big-ticket purchases.",
      "Back-to-school season brings loss-leader pricing on supply basics — the best stocking-up window of the year.",
      "Staples-brand ink undercuts OEM cartridges substantially — run the comparison before buying name-brand toner.",
    ],
    faqs: [
      {
        q: "Is Staples Easy Rewards worth it?",
        a: "Yes — free membership unlocks member pricing store-wide and points convert to reward certificates. It's the baseline for getting real prices at Staples.",
      },
      {
        q: "When is the best time to buy office supplies?",
        a: "Back-to-school season (July-September) for basics — loss-leader pricing on paper, pens, and supplies. Furniture and tech deals rotate weekly via category coupons and clearance.",
      },
      {
        q: "Does Staples do price matching?",
        a: "Staples has a price-match policy against select competitors — check current terms, and stack the comparison with an applicable category coupon for the best effective price.",
      },
    ],
  },

  nordstrom: {
    slug: "nordstrom",
    name: "Nordstrom",
    retailers: ["nordstrom"],
    network: "rakuten",
    programStatus: "joinable",
    category: "Fashion",
    tagline: "Anniversary Sale is the event — the rest of the year is Nordy Club and Rack math.",
    about: [
      "Nordstrom's discount calendar centers on one genuinely important event: the Anniversary Sale, which is structurally different from every other retailer's sale — it's new-season merchandise marked down before the season, not clearance of old stock. That inversion makes it the real buying window for fall wardrobes. Everything else on the calendar (Half-Yearly sales, Designer Clearance) follows the normal end-of-season pattern and is good but less unusual.",
      "The Nordy Club rewards program is straightforward value: points per dollar converting to Nordstrom Notes, with member tiers unlocking early Anniversary Sale access — which matters because the best items genuinely sell out during the early-access window. Nordstrom cardholders get the highest tier of access and extra points days; for regular Nordstrom shoppers the card math is favorable, for occasional shoppers the free Club membership is the right tier.",
      "Nordstrom Rack is the off-price arm and operates as a separate discount channel — Nordstrom merchandise flows there at markdowns alongside purpose-bought off-price inventory. Clear the Rack events add extra percentages off clearance, producing the deepest effective prices in the Nordstrom ecosystem. For deal purposes: Anniversary Sale for new-season, end-of-season sales for current-season, Rack for the deepest everyday discounts on the same brands.",
    ],
    tips: [
      "Anniversary Sale is the real event — new-season items discounted before the season starts, which inverts the normal clearance model.",
      "Nordy Club early access matters — the best Anniversary items sell out before general access opens.",
      "Clear the Rack events at Nordstrom Rack add extra percentage off clearance — the deepest ecosystem pricing.",
      "End-of-season sales are solid but conventional — save your patience for Anniversary timing on big wardrobe purchases.",
    ],
    faqs: [
      {
        q: "What is the Nordstrom Anniversary Sale?",
        a: "Nordstrom's flagship summer event where new fall merchandise is discounted before the season — the reverse of a normal clearance sale. It's the best buying window for new-season items; Nordy Club members get early access by tier.",
      },
      {
        q: "Is the Nordy Club worth joining?",
        a: "Yes — free membership earns points toward Nordstrom Notes and unlocks Anniversary Sale early access. The store card adds higher-tier benefits but is only worth it for regular Nordstrom shoppers.",
      },
      {
        q: "Is Nordstrom Rack the same merchandise?",
        a: "Partially — Nordstrom sends markdowns there, but the Rack also buys off-price inventory directly. Clear the Rack events (extra percentage off clearance) are the deepest discount windows.",
      },
    ],
  },

  home_depot: {
    slug: "home-depot",
    name: "Home Depot",
    retailers: ["home_depot"],
    network: "none",
    programStatus: "none",
    category: "Home Improvement",
    tagline: "Special Buy of the Day and pro-grade timing — the orange store's real deal channels.",
    about: [
      "Home Depot's deal structure is more sophisticated than its big-box image suggests. The Special Buy of the Day is the flagship daily deal — rotating deep markdowns on specific categories, announced each morning online. Over that sits a layered promotional calendar: Spring Black Friday (the biggest event, timed to project season), Memorial Day/Labor Day events, and the end-of-season clearances where patio furniture, grills, and seasonal items drop steeply.",
      "The Pro and Pro Xtra programs matter even for non-pros on large purchases — bulk pricing tiers and the paint rewards program produce real discounts. Price-match policy covers identical items at major competitors including online, which is the standard move when an item is cheaper elsewhere but you want it today. The tool-rental channel is an underpriced alternative to buying for one-off projects — a tool that costs hundreds to buy rents for tens per day.",
      "Discounted gift cards are the power-user lever: secondary-market Home Depot gift cards sell at a discount, which stacks on top of any sale price — a reliable few-percent-off on top of everything else. Reconditioned tools (HD's refurbished channel) carry warranty at real markdowns, and open-box appliances negotiate in-store — there's actual flex at the register on floor models and dented boxes that doesn't exist online.",
    ],
    tips: [
      "Special Buy of the Day rotates deep daily markdowns — check it before any significant purchase.",
      "Spring Black Friday and end-of-season clearance are the two real deal events — time project purchases around them.",
      "Discounted gift cards from the secondary market stack on top of sale prices — a reliable extra few percent.",
      "Open-box appliances and floor models negotiate in-store — ask at the register; the markdown isn't online.",
    ],
    faqs: [
      {
        q: "When is the best time to buy at Home Depot?",
        a: "Spring Black Friday for project season, end-of-season clearance for patio/grills/seasonal, and the daily Special Buy for specific categories. Discounted gift cards stack on top of any of these.",
      },
      {
        q: "Does Home Depot price match?",
        a: "Yes — identical items at major competitors including online prices, with some exclusions. It's the standard move when an item is cheaper elsewhere but you need it today.",
      },
      {
        q: "Is Home Depot tool rental worth it?",
        a: "For one-off projects, strongly — tools that cost hundreds to buy rent for tens per day. Buying makes sense only when the rental math crosses the purchase price on repeat use.",
      },
    ],
  },

  shein: {
    slug: "shein",
    name: "SHEIN",
    retailers: ["shein"],
    network: "impact",
    programStatus: "joinable",
    category: "Fashion",
    tagline: "Ultra-fast fashion's coupon machine — the real price is always below the sticker.",
    about: [
      "SHEIN's pricing model is engineered so that nobody pays list price: coupon codes are permanent fixtures (the rotating percentage-off codes on the site banner, app, and email/SMS list), flash sales rotate hourly, and the points system discounts repeat purchases. The game isn't finding discounts — it's stacking them correctly: a site-wide coupon plus points redemption plus a flash-sale price produces the real bottom, which is typically 15-25% below the already-low sticker.",
      "The coupon hierarchy matters: new-user codes are the deepest single discount, so the first order should be your biggest. Newsletter and app-exclusive codes rotate; the app carries coupons and daily check-in points that the web storefront doesn't. Points accumulate through purchases, reviews with photos, and daily check-ins — they convert to direct checkout discounts and expire, so they're use-it-or-lose-it value.",
      "Quality expectations should match the price tier — SHEIN is ultra-fast fashion where sizing and fabric quality vary by item, and reviews with photos are the essential quality filter before ordering. Shipping thresholds and the occasional free-shipping promo change the real total on small orders. For returns, check the policy per market — it's the standard weak point of ultra-low-price fashion and worth knowing before stocking a cart.",
    ],
    tips: [
      "Never pay sticker — a site-wide coupon plus points plus flash-sale pricing is the real price, typically 15-25% below listed.",
      "Use your first-order code on a big cart — new-user discounts are the deepest single promo SHEIN offers.",
      "The app has exclusive coupons and daily check-in points the website doesn't — worth installing if you shop regularly.",
      "Reviews with photos are the quality filter — sizing and fabric vary item-to-item, check before ordering.",
    ],
    faqs: [
      {
        q: "How do SHEIN coupons work?",
        a: "Codes rotate on the site banner, app, and email/SMS list — a site-wide coupon stacks with flash-sale prices and redeemable points. The new-user code is the deepest single discount, so apply it to your largest order.",
      },
      {
        q: "Are SHEIN points worth collecting?",
        a: "Yes — they convert directly to checkout discounts and accumulate through purchases, photo reviews, and app check-ins. They expire, so redeem them rather than hoarding.",
      },
      {
        q: "Is SHEIN quality good?",
        a: "It's ultra-fast fashion — quality and sizing vary by item at the price tier. Reviews with customer photos are the reliable filter; check them before ordering anything.",
      },
    ],
  },

  harbor_freight: {
    slug: "harbor-freight",
    name: "Harbor Freight",
    retailers: ["harbor_freight"],
    network: "impact",
    programStatus: "joinable",
    category: "Tools",
    tagline: "The coupon is the price — nobody pays sticker at Harbor Freight.",
    about: [
      "Harbor Freight's entire pricing model is built on coupons: the famous 20%-off-single-item coupon is perpetually available, and the rotating category coupons (specific tool lines at set prices) are where the real deals live. The rule is simple — if you're paying list price at Harbor Freight, you're doing it wrong. The Inside Track Club membership adds a second layer: members-only coupon prices that are often meaningfully below the standard coupon price on the same item.",
      "Product-line knowledge matters more at Harbor Freight than anywhere else: the house brands span disposable-grade (Pittsburgh hand tools are cheap and fine for occasional use) to genuinely competitive (Bauer and Hercules power tools aim at prosumer quality, Icon hand tools target the professional tier). The deal play differs by line — Icon rarely discounts while Pittsburgh and Chicago Electric coupon constantly. Parking Lot Sales and the clearance section stack additional markdowns on already-cheap items.",
      "Free-with-purchase items are the third channel: flashlights, tarps, and screwdriver sets perpetually ride along as freebies with any purchase and a coupon. Warranty terms are the counterweight — the 90-day standard warranty is short, though hand tools carry lifetime replacement. For deal purposes: clip every coupon, know which brand tier you're buying, and time bigger purchases for Parking Lot Sales and holiday events when coupon prices drop below the everyday floor.",
    ],
    tips: [
      "Never pay sticker — the 20% single-item coupon is always available; category coupons beat it on specific items.",
      "Inside Track Club pays for itself on one mid-size purchase — members-only coupon prices undercut the standard ones.",
      "Know the brand tiers: Pittsburgh = disposable, Bauer/Hercules = prosumer, Icon = pro-tier that rarely coupons.",
      "Parking Lot Sales + clearance stack the deepest markdowns; grab the free-with-purchase item on every trip.",
    ],
    faqs: [
      {
        q: "Is the Harbor Freight 20% off coupon always available?",
        a: "Yes — a single-item percentage coupon is perpetually in rotation (app, mailers, site). Category-specific coupons often beat it, so compare both on the item you're buying.",
      },
      {
        q: "Is Inside Track Club worth it?",
        a: "For anyone buying more than occasionally, yes — members-only coupon prices are often 10-20% below standard coupon prices on the same items, so it pays back on one mid-size purchase.",
      },
      {
        q: "Are Harbor Freight tools good quality?",
        a: "It depends on the line — Pittsburgh/Chicago Electric are disposable-tier; Bauer and Hercules compete at prosumer level; Icon targets professionals. Match the tier to the use; warranty terms differ by line.",
      },
    ],
  },

  tractor_supply: {
    slug: "tractor-supply",
    name: "Tractor Supply",
    retailers: ["tractor_supply"],
    network: "impact",
    programStatus: "joinable",
    category: "Farm & Ranch",
    tagline: "Neighbor's Club points and the seasonal clearance rhythm.",
    about: [
      "Tractor Supply's deal architecture is quieter than most retailers — it doesn't run constant percentage-off promos, so the wins come from the Neighbor's Club rewards program, seasonal clearance timing, and the markdown cadence on big-ticket items like mowers, trailers, and power equipment. Neighbor's Club earns points per dollar with member-exclusive pricing on tagged items — the free membership is the entry requirement for real pricing.",
      "Seasonal timing is the main play: heating and winter supplies clear in spring, cooling and fans clear in fall, and outdoor power equipment sees its real markdowns at season end and during tent/sale events. Pet and animal feed deals rotate through the flyer — recurring consumable purchases benefit from autoship-style repeat pricing and periodic brand promos. The price-match policy covers identical items at major competitors, useful on brands carried everywhere.",
      "For big equipment — zero-turns, attachments, trailers — the display/floor model and open-box asks are real: store managers have markdown flexibility on units with cosmetic damage or discontinued models, something the website never shows. Delivery economics matter on heavy items; free-shipping thresholds and ship-to-store change the real comparison against farm-co-op and big-box competitors.",
    ],
    tips: [
      "Neighbor's Club is the entry point — member pricing applies across tagged items, and points convert to rewards.",
      "Seasonal clearance is the big win — winter items in spring, summer items in fall, power equipment at season end.",
      "Ask about floor models and cosmetic-damage markdowns on big equipment — real discounts that never appear online.",
      "Compare delivered price on heavy items — ship-to-store versus freight changes the math against competitors.",
    ],
    faqs: [
      {
        q: "Is Tractor Supply Neighbor's Club worth it?",
        a: "Yes — it's free and unlocks member pricing plus points on every purchase. For recurring feed and supply purchases it adds up steadily.",
      },
      {
        q: "When does Tractor Supply have sales?",
        a: "Rather than constant promos, the real events are seasonal clearances and periodic sale events on power equipment — plus ongoing flyer deals on feed and consumables.",
      },
      {
        q: "Does Tractor Supply price match?",
        a: "Yes — identical items at major competitors, with standard exclusions. Useful for brands stocked everywhere like tools and pet food.",
      },
    ],
  },

  jcpenney: {
    slug: "jcpenney",
    name: "JCPenney",
    retailers: ["jcpenney"],
    network: "impact",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "Coupon-stacking department store math — the sale price is just the start.",
    about: [
      "JCPenney is one of the last true coupon-stackers: a typical purchase can combine a sitewide or category coupon, a rewards redemption, and a sale price — the 'real' price is routinely 40-60% under the inflated list. The perpetual-sale model means list prices are fiction, but the coupon layer is genuine: $10-off-$25-style coupons appear regularly and represent real additional discounts on already-marked-down merchandise.",
      "JCPenney Rewards feeds the stack: points convert to reward certificates that apply on top of coupons and sales. The free-shipping threshold and frequent free-shipping-to-store option change the math on small orders. Clearance is where the deepest cuts live — JCPenney clearance events take additional percentages off already-red ticket prices, producing some of the cheapest legitimate brand-name apparel pricing in department retail.",
      "Private-label lines (a.n.a, St. John's Bay, Worthington, Stafford) are where the everyday value sits — decent quality at promo prices that undercut comparable brands at Macy's and Kohl's. Sephora-inside-JCPenney follows Sephora's promo calendar rather than JCPenney's coupon rules — coupons generally exclude it. The Power of Ten-style doorbuster events remain the traffic drivers.",
    ],
    tips: [
      "Stack everything: coupon + rewards certificate + sale price is the standard move — never buy at just the sale price.",
      "$10-off-$25-type coupons are real money — threshold-shop your cart to hit them.",
      "Clearance + additional-percentage-off events produce the cheapest brand-name apparel pricing in the category.",
      "Sephora-in-JCP follows Sephora's promo rules, not JCP coupons — treat it as a separate store.",
    ],
    faqs: [
      {
        q: "Do JCPenney coupons stack?",
        a: "Yes — coupons typically stack with sale prices and rewards certificates, which is how the deep effective discounts happen. Read per-coupon exclusions (Sephora, some brands, some categories).",
      },
      {
        q: "Is JCPenney Rewards worth it?",
        a: "Yes — free program, points convert to certificates that stack with coupons. For regular shoppers it's an additional discount layer on every order.",
      },
      {
        q: "When is JCPenney cheapest?",
        a: "Clearance events with additional-percentage-off markdowns, plus coupon-drop weekends — combine the two for the deepest pricing.",
      },
    ],
  },

  etsy: {
    slug: "etsy",
    name: "Etsy",
    retailers: ["etsy"],
    network: "awin",
    programStatus: "joinable",
    category: "Marketplace",
    tagline: "No sitewide sales — the deal game is per-shop coupons and patience.",
    about: [
      "Etsy discounts work completely differently from normal retail: there's no sitewide sale calendar because every shop sets its own pricing. The real deal channels are per-shop sales (sellers run their own percentage-off events), favorited-item price-drop notifications (the single most useful deal tool on the platform — Etsy emails you when a favorited item goes on sale), and coupon codes individual shops send to past customers or abandon-cart shoppers.",
      "The favoriting mechanic is the core strategy: favorite items you want but don't need immediately — sellers see aggregate favorites and frequently run sales to convert them, and Etsy's own emails surface price drops and 'items in your cart are on sale' notifications. Abandoned-cart discounts are real too: leaving an item in your cart for a day or two sometimes triggers a seller coupon.",
      "Price discovery on Etsy means comparing across sellers — the same mass-produced item often lists at multiple shops at different prices (many 'handmade' items are the same wholesale goods). Reverse image searching suspicious listings reveals whether you're paying handmade prices for factory goods. Free-shipping thresholds vary per shop; bundling multiple items from one seller usually beats scattered single-item orders once shipping enters the math.",
    ],
    tips: [
      "Favorite items you want — price-drop and sale notifications are Etsy's best built-in deal tool.",
      "Leaving items in your cart can trigger seller coupons — patience literally discounts.",
      "Compare across sellers for the same item — mass-produced goods sell at many shops at different prices.",
      "Reverse-image-search 'handmade' listings that seem generic — don't pay artisan prices for factory goods.",
    ],
    faqs: [
      {
        q: "Does Etsy have sales?",
        a: "No sitewide sales — individual shops run their own promotions. Etsy sends price-drop and sale notifications for favorited items, which is the most reliable way to catch discounts.",
      },
      {
        q: "Do Etsy sellers send coupon codes?",
        a: "Yes — many send coupons to past customers, shop followers, and abandoned carts. Favoriting and following shops surfaces their sale events too.",
      },
      {
        q: "Are Etsy prices negotiable?",
        a: "Sometimes — many sellers accept questions/offers via messages, especially on made-to-order or high-priced items. Polite direct asks work more often than people expect.",
      },
    ],
  },

  bjs: {
    slug: "bjs",
    name: "BJ's Wholesale",
    retailers: ["bjs"],
    network: "impact",
    programStatus: "joinable",
    category: "Warehouse Club",
    tagline: "The coupon-clipping warehouse club — BJ's stacks where Costco doesn't.",
    about: [
      "BJ's differentiates itself from Costco and Sam's Club in one deal-relevant way: it accepts manufacturer coupons AND issues its own store coupons — and they stack on the same item. That's unique in warehouse retail: a BJ's store coupon plus a manufacturer coupon plus the already-low unit price produces effective discounts no other club matches. The coupon book and app are the operating system for BJ's deals — clip before every trip.",
      "Membership math: the base membership runs cheaper than Costco's, and discounted membership promos appear regularly for new members (typically half-price or better first-year offers — never pay full price to join). The BJ's credit card adds percentage-back rewards that stack with coupon savings. Gas station pricing at BJ's locations is consistently among the cheapest in its markets — a quiet but real member benefit.",
      "Private label is the other lever: Wellsley Farms and Berkley Jensen match the Kirkland play at similar or better prices, and they're the lines where stacked coupons appear most often. Same-day delivery and curbside pickup promotions rotate; for deal purposes, in-club prices plus coupons remain the floor — delivery adds convenience costs that usually outweigh the savings unless a promo offsets them.",
    ],
    tips: [
      "Stack store + manufacturer coupons on the same item — unique among warehouse clubs and the core BJ's deal move.",
      "Never pay full membership price — discounted new-member promos run constantly.",
      "Wellsley Farms/Berkley Jensen private label = the Kirkland play, and where stacked coupons appear most.",
      "BJ's gas pricing is consistently among the cheapest in-market — factor it into the membership value.",
    ],
    faqs: [
      {
        q: "Does BJ's accept manufacturer coupons?",
        a: "Yes — uniquely among warehouse clubs, BJ's accepts manufacturer coupons AND stacks them with BJ's store coupons on the same item, producing the deepest per-unit prices in club retail.",
      },
      {
        q: "Is BJ's cheaper than Costco?",
        a: "On stacked-coupon items, often yes; on staple goods they're comparable. BJ's membership fees run lower and discounted join promos are constant. The gas pricing is competitive in both.",
      },
      {
        q: "How do I get a cheap BJ's membership?",
        a: "Never pay list — new-member promos offering half-off or better first-year pricing run almost continuously online.",
      },
    ],
  },

  walgreens: {
    slug: "walgreens",
    name: "Walgreens",
    retailers: ["walgreens"],
    network: "impact",
    programStatus: "joinable",
    category: "Pharmacy & Essentials",
    tagline: "myWalgreens cash + register rewards — the classic drugstore game.",
    about: [
      "Walgreens deal mechanics revolve around myWalgreens cash rewards: rotating offers (earn Walgreens Cash on specific categories or basket sizes) stack with sale prices, manufacturer coupons, and paperless clipped coupons in the app. The classic drugstore stacking sequence — sale price, clipped coupon, manufacturer coupon, register-reward-style Walgreens Cash earned back — still works and produces items at or below free on good weeks.",
      "The weekly ad rotates the earn/burn offers; the skilled play is pairing 'spend X earn Y' promos with items already on sale plus coupons. Photo deals deserve special mention: Walgreens photo promo codes (deep percentages off prints and gifts) rotate constantly and are among the best values in photo printing. Clearance tags (orange stickers) mark in-store markdowns that vary by location — scanning in the app verifies the local price.",
      "Prescription economics matter for regulars: Walgreens' prescription savings options and insurance-versus-discount-card comparisons are worth checking per medication — the cash discount price sometimes beats the insurance copay. Same-day pickup avoids shipping costs entirely and pickup orders still earn rewards. The honest summary: this is a store where the sticker price is for people who don't clip — the real prices live behind the app.",
    ],
    tips: [
      "Stack the classic sequence: sale price + app coupon + manufacturer coupon + Walgreens Cash earned — items regularly go near-free.",
      "Photo promo codes are among the best deals in printing — check for current codes before any photo order.",
      "Compare insurance copay versus cash discount price on prescriptions — cash sometimes wins.",
      "Pick-up orders earn the same rewards and skip shipping entirely.",
    ],
    faqs: [
      {
        q: "How does myWalgreens cash work?",
        a: "Rotating offers earn Walgreens Cash on eligible purchases (categories or spend thresholds), redeemable on future orders — it stacks with sale prices and coupons, which is how items go near-free.",
      },
      {
        q: "Does Walgreens still do Register Rewards?",
        a: "The mechanics live on through myWalgreens Cash offers and clipped app coupons — the stacking sequence (sale + coupon + earned rewards) still produces the classic drugstore deals.",
      },
      {
        q: "Are Walgreens photo deals good?",
        a: "Yes — rotating promo codes take deep percentages off prints, photo books, and gifts; check for a current code before ordering since one is almost always active.",
      },
    ],
  },

  cvs: {
    slug: "cvs",
    name: "CVS",
    retailers: ["cvs"],
    network: "impact",
    programStatus: "joinable",
    category: "Pharmacy & Essentials",
    tagline: "ExtraBucks are the currency — the receipt coupon machine explained.",
    about: [
      "CVS runs the most sophisticated loyalty-economics system in drugstore retail: ExtraBucks rewards print on receipts and function as near-cash on future purchases. The deal engine is the weekly ad's 'buy X, earn Y ExtraBucks' offers — paired with manufacturer coupons and the personalized coupons the app and receipt printer generate (CRTs), skilled shoppers routinely extract products at 50-80% off or better. The famous long receipts aren't a joke — they're the deal system.",
      "The app is mandatory infrastructure: clipped digital coupons, personalized weekly offers (often 'spend $20 get $5 ExtraBucks' tailored to your history), and the ExtraCare card tracking that feeds them. ExtraCare Plus membership adds a monthly reward and free shipping/delivery perks — worth it for regular CVS shoppers, skip it for occasional ones. Stacking rules are generous: manufacturer coupon + store coupon + ExtraBucks earned + ExtraBucks redeemed can all apply to one transaction.",
      "Beauty products are the sleeper category — beauty rewards programs inside CVS add another earning layer on top of ExtraBucks. Clearance tags in-store mark markdowns that still earn and accept ExtraBucks. For prescriptions: the CVS savings programs and comparison between insurance copay and discount-card cash prices are worth running per medication.",
    ],
    tips: [
      "ExtraBucks are near-cash — build transactions around weekly 'buy X earn Y' offers plus coupons.",
      "The app is required — clipped coupons + personalized weekly offers + CRTs all feed the stack.",
      "Manufacturer + store coupon + ExtraBucks earned + ExtraBucks spent can hit one transaction simultaneously.",
      "Beauty purchases earn an extra rewards layer — route cosmetics spending through CVS when the offers align.",
    ],
    faqs: [
      {
        q: "How do CVS ExtraBucks work?",
        a: "Weekly ad offers award ExtraBucks rewards on qualifying purchases, printed on receipts and redeemable like cash on future transactions — combined with manufacturer and store coupons, items routinely hit 50-80% off.",
      },
      {
        q: "Is ExtraCare Plus worth it?",
        a: "For regular CVS shoppers, yes — the monthly reward plus shipping/delivery perks pay back quickly. Occasional shoppers should stick with the free tier.",
      },
      {
        q: "Why are CVS receipts so long?",
        a: "They print your personalized coupons (CRTs) — targeted discounts based on purchase history. They're actual usable coupons, not filler.",
      },
    ],
  },

  dollar_general: {
    slug: "dollar-general",
    name: "Dollar General",
    retailers: ["dollar_general"],
    network: "impact",
    programStatus: "joinable",
    category: "Discount Store",
    tagline: "$5-off-$25 Saturday math — the digital coupon basics.",
    about: [
      "Dollar General's deal system centers on the recurring $5-off-$25 digital coupon — typically valid Saturdays — which is effectively a 20%+ discount on a well-planned basket. The DG app is the operating system: digital manufacturer coupons stack with the $5-off-$25, weekly ad markdowns, and clearance prices to produce genuinely cheap household staples — this is one of the few stores where coupon stacking on food and essentials still produces outsized percentage savings.",
      "The penny-list phenomenon is the extreme end: items clearanced to one cent when they fail to sell through. Penny items aren't officially advertised — they surface through community tracking and clearance-pattern knowledge (certain tag colors and date codes indicate pending penny markdowns). More practically: the clearance events offering additional percentages off already-reduced prices are the reliable version of the same play.",
      "DG's private label (Clover Valley, DG Home, Studio Selection) carries most of the store's value proposition on everyday items — comparable quality to name brands at lower prices before any coupon. Digital coupon availability varies — clipping in the app is required, and coupons are single-use. The honest play: clip everything in the app weekly, plan a Saturday basket around the $5-off-$25 plus item-level coupons, and check the clearance aisle for the additional-percentage signs.",
    ],
    tips: [
      "The $5-off-$25 Saturday coupon is the backbone — plan a weekly basket around it plus item-level digital coupons.",
      "Clip every relevant digital in the app — coupons are single-use and the good ones disappear.",
      "Clearance events take additional percentages off markdowns — the reliable version of penny-item hunting.",
      "Private label (Clover Valley, DG Home) is the everyday value floor — compare against name brands before couponing.",
    ],
    faqs: [
      {
        q: "How does the Dollar General $5 off $25 work?",
        a: "A digital coupon in the DG app, typically valid Saturdays — stacks with digital manufacturer coupons and sale prices, effectively a 20%+ discount on a planned basket.",
      },
      {
        q: "What is Dollar General penny shopping?",
        a: "Items that fail to sell eventually clearance to one cent in the register system. It's not advertised — community trackers flag likely penny items by tag patterns. The reliable version is the additional-percentage-off clearance events.",
      },
      {
        q: "Do Dollar General digital coupons stack?",
        a: "Yes — store offers like $5-off-$25 stack with manufacturer digital coupons on individual items, which is where the strong effective discounts come from.",
      },
    ],
  },

  qvc: {
    slug: "qvc",
    name: "QVC",
    retailers: ["qvc"],
    network: "impact",
    programStatus: "joinable",
    category: "TV Shopping",
    tagline: "Today's Special Value + Easy Pay — the bundle-and-spread model.",
    about: [
      "QVC's deal engine has three distinct mechanisms. The Today's Special Value is the flagship: one item per day at a genuinely deep discount, typically the best price that item sees all year. Easy Pay is the second — interest-free installment pricing that spreads cost without markup, useful for managing cash flow on bigger items (though it's convenience, not a discount). The third is QVC's exclusive bundles: products packaged with extras you can't get at retail, where the comparison is bundle-value not sticker-price.",
      "Clearance and 'As Is' sections carry the deeper everyday discounts — open-box and returned items with warranty at real markdowns. First-order discounts for new customers appear regularly (typically $10-30 off a first purchase). The brand exclusive launches — QVC gets early or exclusive access on certain brands — mean 'cheapest place to buy' is sometimes literally the only place to buy.",
      "Where QVC pricing genuinely wins: beauty bundles (IT Cosmetics, philosophy, and similar brands package exclusives that undercut retail per-ounce), kitchen appliances in TSV events (historically strong pricing on Ninja, KitchenAid, Vitamix), and holiday gift sets. Where it doesn't: commodity electronics and anything Amazon prices aggressively — always cross-check the TSV against retail before assuming the 'special value' is special.",
    ],
    tips: [
      "Today's Special Value = usually the item's best price of the year — but cross-check against retail before assuming.",
      "Beauty bundles and exclusive kits are where QVC genuinely beats retail on per-ounce value.",
      "Easy Pay is interest-free convenience, not a discount — use it for cash flow, don't mistake it for savings.",
      "As Is + clearance sections carry real markdowns on open-box items with warranty.",
    ],
    faqs: [
      {
        q: "Is QVC's Today's Special Value a real deal?",
        a: "Usually yes — TSV pricing is typically the item's best price of the year, especially on beauty bundles and kitchen appliances. Always cross-check against Amazon/retail to confirm.",
      },
      {
        q: "What is Easy Pay?",
        a: "Interest-free installment payments spread over months — a cash-flow convenience, not a discount. The total equals the listed price split into payments.",
      },
      {
        q: "Does QVC have clearance?",
        a: "Yes — the clearance and 'As Is' (open-box/returned) sections carry real markdowns with warranty coverage.",
      },
    ],
  },

  footlocker: {
    slug: "footlocker",
    name: "Foot Locker",
    retailers: ["footlocker"],
    network: "impact",
    programStatus: "joinable",
    category: "Sneakers",
    tagline: "FLX points and the release-calendar game — hype vs. discount.",
    about: [
      "Foot Locker deals split into two separate worlds: hyped releases that sell at (or above) retail and never discount, and the general catalog that follows normal retail markdown cycles. FLX Rewards is the connective tissue — points per purchase, member-exclusive access windows for hyped drops, and periodic rewards certificates. For hyped releases, the 'deal' is access: FLX status improves raffle odds and early-window purchasing on drops that sell out instantly.",
      "The general catalog is where actual discounts live: the sale section runs deep on non-hyped colorways and previous-season models — the same shoe tech at 30-50% off because the colorway didn't hype. Restock alerts matter for popular models returning to retail price — beating the resellers to a restock is the difference between retail and resale markup. The clearance section compounds: additional-percentage-off-clearance events produce the lowest legitimate prices on mainstream sneaker models.",
      "Store-versus-online dynamics: in-store markdowns sometimes differ from online pricing, and in-store pickup avoids shipping. Student/military discounts exist (verification-based). The honest play: separate hype purchases (where you pay retail and thank FLX for access) from catalog purchases (where patience and the sale section do the work).",
    ],
    tips: [
      "Split purchases into hype vs. catalog — hype needs FLX access and speed; catalog needs patience and the sale section.",
      "Non-hyped colorways of the same model drop 30-50% — identical tech, just the wrong colors for the hype cycle.",
      "Restock alerts beat resale markup — sign up for notifications on models you want.",
      "Additional-percentage-off clearance events produce the floor prices on mainstream models.",
    ],
    faqs: [
      {
        q: "Does Foot Locker have sales on hyped releases?",
        a: "No — hyped drops sell at retail (or above). The 'deal' on hyped releases is FLX member access and raffle priority. General-catalog shoes follow normal markdown cycles.",
      },
      {
        q: "Is FLX Rewards worth joining?",
        a: "Yes — free membership earns points and, more importantly, improves access to limited releases through member windows and raffles.",
      },
      {
        q: "Where are the best Foot Locker deals?",
        a: "The sale and clearance sections — non-hyped colorways of current models at 30-50% off, with additional-percentage-off clearance events producing the floor prices.",
      },
    ],
  },

  lego: {
    slug: "lego",
    name: "LEGO",
    retailers: ["lego"],
    network: "rakuten",
    programStatus: "joinable",
    category: "Toys",
    tagline: "Insiders points, GWPs, and the retired-set math.",
    about: [
      "LEGO discounts are famously restrained — the brand protects its pricing and rarely runs deep sitewide sales. The real LEGO deal system is three-layered: Insiders loyalty points (earned per purchase, redeemable for discounts and exclusive sets), Gift-With-Purchase promotions (free exclusive mini-sets at spend thresholds — often the best 'discount' LEGO offers since many GWPs become collectible), and Double-Insiders-Points events that effectively function as deferred ~10% rebates.",
      "Where actual markdowns live: retailer clearance (Amazon, Walmart, Target clear LEGO sets deeper than LEGO.com ever does — particularly when sets retire or during store inventory resets), LEGO.com's own sale section (real but modest discounts), and the Certified/refurbished-style 'bricks & pieces' channels. Retired sets appreciate — buying sets at retail before retirement and holding is an actual investment pattern for certain lines, which inverts normal deal logic: sometimes full price IS the deal.",
      "Timing patterns worth knowing: GWPs rotate monthly-ish with themed promotions; Double-Points events hit predictable windows (Insiders Weekend, Black Friday-adjacent); retiring-set lists publish in advance — the 'Last Chance' tags are real signals. For big sets, stacking Insiders points + a GWP + a double-points event produces the best effective value LEGO.com offers; for small sets, retailer clearance beats everything.",
    ],
    tips: [
      "Join Insiders (free) — points + GWP exclusives + early set access are the entire LEGO deal ecosystem.",
      "Buy big sets during Double-Points events with an active GWP — the best stack LEGO.com offers.",
      "Retailer clearance (Amazon/Walmart/Target) beats LEGO.com pricing on retiring and small sets.",
      "Watch the Last Chance list — buying retiring sets at retail beats paying aftermarket prices later.",
    ],
    faqs: [
      {
        q: "Does LEGO ever go on sale?",
        a: "Rarely deep — the sale section exists but the real value is Insiders points, Gift-With-Purchase promos, and Double-Points events. Retailers clear LEGO sets deeper than LEGO.com does.",
      },
      {
        q: "What is a LEGO GWP?",
        a: "Gift With Purchase — free exclusive mini-sets at spend thresholds, rotating monthly. Many GWPs become collectible, making them effectively the best discount LEGO offers.",
      },
      {
        q: "When is the best time to buy LEGO?",
        a: "Double-Insiders-Points events with an active GWP for direct purchases; retailer clearance events and the Last Chance retirement list for marked-down sets.",
      },
    ],
  },

  microsoft: {
    slug: "microsoft",
    name: "Microsoft Store",
    retailers: ["microsoft"],
    network: "impact",
    programStatus: "joinable",
    category: "Software & Hardware",
    tagline: "Surface pricing cycles, Rewards points, and the education discount.",
    about: [
      "Microsoft Store deals follow hardware-generation cycles: Surface devices discount meaningfully when new models approach and during the major sale events (Black Friday, back-to-school, holiday). The education store discount (students, parents, educators — verified) takes a standing percentage off Surface hardware and accessories — stackable with some promotions and one of the more generous standing discounts in tech retail.",
      "Microsoft Rewards is the sleeper channel: points earned from Bing searches and purchases convert to gift cards usable in the store — a slow-but-real discount stream for anyone in the ecosystem. Xbox deals follow the gaming rhythm: Game Pass subscription promos (the famous $1-intro offers rotate), console bundles during launches and holidays, and deep game sales through the store's digital marketplace — the weekly Deals with Gold/Game Pass discounts are a standing rotation.",
      "Refurbished Surface devices on the Microsoft store carry warranty at real markdowns — the certified-refurb channel is underpriced versus new for identical warranty coverage on many models. Trade-in credit on old devices stacks during promo windows. For software: Microsoft 365 subscriptions discount during events and via bundles with hardware purchases — buying standalone at list is rarely the optimal path.",
    ],
    tips: [
      "Education store discount is standing and meaningful — verify once, apply to Surface hardware and accessories.",
      "Surface refreshes cycle annually — last-gen models at clearance undercut the new mid-tier.",
      "Microsoft Rewards converts Bing activity into store gift cards — a free discount stream for ecosystem users.",
      "Certified refurbished Surface = same warranty, real markdown — check before buying new.",
    ],
    faqs: [
      {
        q: "Does Microsoft Store have a student discount?",
        a: "Yes — verified students, parents, and educators get a standing percentage off Surface devices and accessories through the education store, stackable with some promotions.",
      },
      {
        q: "When do Surface devices go on sale?",
        a: "Model-refresh windows and major events (Black Friday, back-to-school) — last-generation Surfaces clear at real markdowns. Certified refurbished is the year-round discount channel.",
      },
      {
        q: "Is Microsoft Rewards real money?",
        a: "Yes — points from Bing searches and purchases convert to gift cards usable in the Microsoft Store. Slow accumulation but genuinely free discount for anyone already in the ecosystem.",
      },
    ],
  },

  petco: {
    slug: "petco",
    name: "Petco",
    retailers: ["petco"],
    network: "impact",
    programStatus: "joinable",
    category: "Pet Supplies",
    tagline: "Vital Care rewards vs. repeat-delivery math — the Petco playbook.",
    about: [
      "Petco's deal architecture mirrors PetSmart's but with its own wrinkles: Vital Care rewards earns per-purchase points convertible to discounts, and Vital Care Premier (the paid tier) bundles monthly rewards plus discounts on services — worth doing the math on if you're a frequent buyer since the monthly reward alone can cover the fee. Repeat Delivery is Petco's autoship play — first-order discounts plus ongoing percentage savings on consumables.",
      "The promotional rhythm: sitewide percentage-off events run regularly (20-30% off order promos), category events target food/litter/aquatics on rotation, and buy-online-pickup-in-store promos discount orders that walk-in prices don't get. The price-match policy covers major online competitors including Chewy and Amazon — the standard move when the item is needed same-day but priced lower elsewhere.",
      "Grooming and veterinary services run their own promo calendar — first-visit discounts and service bundles are standard. Petco's clearance and 'last chance' sections rotate meaningful markdowns on discontinued lines. For heavy consumables (food, litter), comparing repeat-delivery-plus-rewards math against Chewy's autoship is the honest evaluation — Petco's edge is same-day pickup and service integration; Chewy's edge is often the shipped price floor.",
    ],
    tips: [
      "First repeat-delivery order discount is the deepest single promo — use it on the biggest consumable order.",
      "Vital Care Premier pays for itself on the monthly reward alone if you shop regularly — run your own numbers.",
      "Price-match covers Chewy and Amazon — use it for same-day needs priced lower online.",
      "Pickup promos discount online-order prices below walk-in — check for codes before shopping in person.",
    ],
    faqs: [
      {
        q: "Is Petco Vital Care Premier worth it?",
        a: "For regular shoppers, yes — the monthly reward and service discounts typically exceed the membership fee. Occasional buyers should stay on the free Vital Care tier.",
      },
      {
        q: "Is Petco or Chewy cheaper?",
        a: "Compare repeat-delivery + Vital Care rewards math against Chewy autoship per product — Petco wins on same-day pickup and integrated services; Chewy often wins the shipped price on heavy consumables.",
      },
      {
        q: "Does Petco price match?",
        a: "Yes — major online competitors including Chewy and Amazon on identical items. Especially useful for same-day needs when the online price is lower.",
      },
    ],
  },

  gap: {
    slug: "gap",
    name: "Gap",
    retailers: ["gap"],
    network: "impact",
    programStatus: "joinable",
    category: "Apparel",
    tagline: "40%-off-everything is the base case — the real floor is deeper.",
    about: [
      "Gap's pricing has a clear rhythm: '40% off everything' promos are so constant they function as the real price, with deeper events (50% off, or 40% + additional percentage at checkout) hitting regularly. Paying list price at Gap is always optional — a promo code exists essentially every day of the year. The counterweight: promo exclusions on new arrivals and collab items mean the freshest merchandise sometimes holds price while everything else discounts.",
      "Gap Rewards/GapCash is the second layer: GapCash earn-and-burn cycles award coupon-value certificates for purchases during earning windows, redeemable in later windows — effectively a deferred discount for repeat shoppers. The shared-brand advantage: Gap, Old Navy, Banana Republic, and Athleta run the same rewards ecosystem, so points and GapCash work across the family — useful for consolidating promo-chasing into one account.",
      "Clearance is where the real floor lives: Gap clearance with an additional-percentage-off promo code hits some of the cheapest legitimate basics pricing available — tees, denim, and kids' clothes at a few dollars each. The factory/outlet channel (Gap Factory) runs separate pricing and promos — similar-looking items at lower quality tiers, so compare fabric weights rather than assuming equivalence. For deal purposes: wait for 40%+ promos on current items, shop clearance with stacked codes for the deepest cuts.",
    ],
    tips: [
      "40% off is the real price — never buy at list; a promo exists essentially every day.",
      "GapCash earn-and-burn rewards repeat shoppers — time big purchases inside earning windows.",
      "Clearance + additional-off promo = the cheapest legitimate basics pricing in mall retail.",
      "Gap/Old Navy/Banana Republic/Athleta share the rewards program — consolidate into one account.",
    ],
    faqs: [
      {
        q: "Is Gap always on sale?",
        a: "Effectively yes — 40%-off promos run near-constantly. Deeper events (50%+ or stacked checkout discounts) hit regularly; list price is essentially never the price to pay.",
      },
      {
        q: "How does GapCash work?",
        a: "Purchases during earning windows accumulate GapCash certificates redeemable in later redemption windows — a deferred discount for repeat customers that stacks with promos.",
      },
      {
        q: "Is Gap Factory the same quality?",
        a: "No — Gap Factory is a separate made-for-outlet line at lower price/quality tiers. Similar styling, different fabric weights — don't assume mainline equivalence.",
      },
    ],
  },

  bed_bath_beyond: {
    slug: "bed-bath-beyond",
    name: "Bed Bath & Beyond",
    retailers: ["bed_bath_beyond"],
    network: "impact",
    programStatus: "joinable",
    category: "Home Goods",
    tagline: "The post-Overstock relaunch — flash sales and the 20% coupon legacy.",
    about: [
      "Bed Bath & Beyond relaunched as an online-only retailer under Beyond Inc. after acquiring the brand post-bankruptcy — the physical stores are gone, and the new model is a web-first home-goods store running flash sales and rotating promos. The famous Big Blue 20% coupons are gone with the old chain; the new deal architecture is closer to Wayfair's: perpetual promotions, category events, and clearance cycles rather than a signature coupon.",
      "The deal mechanics worth knowing: sitewide percentage-off events run frequently, category-specific sales (bedding, bath, kitchen) rotate on a predictable cadence, and the clearance section carries real markdowns on overstocks and discontinued lines. Email signup discounts (typically a first-order percentage) apply to new accounts. The Beyond+ membership-style program offers perks for regular buyers — worth checking current terms since the program structure has evolved since the relaunch.",
      "Comparison discipline matters here more than most stores: many of the same house-brand and name-brand items sell at Wayfair (Beyond's sister platform) and Amazon at different prices, and the overlap is significant — cross-check before assuming the 'sale' price is the market floor. Free-shipping thresholds change the math on small orders; for big items the delivered price is the comparison.",
    ],
    tips: [
      "Cross-check against Wayfair and Amazon — the same items sell across sister platforms at different prices.",
      "Flash sales rotate constantly — the 'deal' is timing, not coupons; the old 20%-off-anything era is over.",
      "Email signup discount applies to first orders — stack it with an active sitewide promo.",
      "Clearance carries real markdowns on discontinued lines — check it before buying current-season items.",
    ],
    faqs: [
      {
        q: "Do the old 20% Bed Bath & Beyond coupons still work?",
        a: "No — the Big Blue coupon era ended with the original chain's bankruptcy. The relaunched online-only store runs flash sales and sitewide promos instead.",
      },
      {
        q: "Is the new Bed Bath & Beyond the same company?",
        a: "No — Beyond Inc. (Overstock's parent) bought the brand and relaunched it online-only. It's a different retailer under the same name.",
      },
      {
        q: "Does Bed Bath & Beyond have good deals?",
        a: "Sitewide percentage events and clearance carry real discounts — but cross-check against Wayfair and Amazon, since identical items often sell across the overlapping platforms at different prices.",
      },
    ],
  },

  rei: {
    slug: "rei",
    name: "REI",
    retailers: ["rei"],
    network: "avantlink",
    programStatus: "joinable",
    category: "Outdoor",
    tagline: "The dividend is the discount — co-op math most shoppers leave on the table.",
    about: [
      "REI's deal structure runs on the co-op model: the $30 lifetime membership pays a ~10% annual dividend on eligible full-price purchases, which effectively reprices the entire store. The dividend doesn't apply to sale items — but REI's member coupons (typically 20% off one full-price item, several times a year) let you apply the discount exactly where you want it, including premium brands that never go on open sale like Garmin, Yeti, and Arc'teryx.",
      "The Garage (formerly the Outlet) is the second channel: past-season and returned gear at 30-70% off, with the deepest cuts during Garage Sales. Returns are the interesting edge — REI's famously generous return policy means Garage inventory includes lightly-used gear at heavy markdowns, and stock rotates constantly, so checking regularly beats waiting for an event.",
      "Timing-wise, the Anniversary Sale in May and the winter clearance cycle in January-February are the tentpoles, but the pattern that matters is simpler: member coupons make full-price items effectively 20-30% off (coupon + dividend), while Garage handles everything you can wait on. For high-ticket items like bikes and kayaks, the dividend alone returns $50-150 — that's real money against retailers that never discount at all.",
    ],
    tips: [
      "Member coupons work on excluded-from-sale brands — that's the cheapest legitimate path to Garmin, Yeti, and Arc'teryx.",
      "The ~10% dividend applies to full-price only — compare coupon-on-full-price versus sale price before checkout.",
      "REI Garage inventory includes returned gear — check it repeatedly; stock is one-off and moves fast.",
      "Free shipping to store kills the shipping fee on anything — useful under the free-ship threshold.",
    ],
    faqs: [
      {
        q: "Is the REI membership worth it?",
        a: "For anyone buying gear more than once, yes — a one-time $30 buys lifetime ~10% back on full-price items plus member coupons. One mid-size purchase typically covers it.",
      },
      {
        q: "When are REI's biggest sales?",
        a: "The Anniversary Sale (May) and winter clearance (January-February) are the tentpoles. Member coupon events run several times a year and are often the better discount on premium brands.",
      },
      {
        q: "What is REI Garage?",
        a: "REI's outlet channel — past-season, discontinued, and returned gear at 30-70% off. Inventory is one-off and rotates constantly, so regular checks beat waiting for sales.",
      },
    ],
  },

  michaels: {
    slug: "michaels",
    name: "Michaels",
    retailers: ["michaels"],
    network: "impact",
    programStatus: "joinable",
    category: "Crafts",
    tagline: "The perpetual coupon lives in the app — plus weekly 40-60% category rotations.",
    about: [
      "Michaels still runs the classic craft-store coupon economy: a perpetual 20-30% off regular-price coupon lives in the app and on the site, and weekly ad rotations take 40-60% off entire categories — framing, floral, storage, seasonal. The core rule: regular price at Michaels is a suggestion. Between the coupon and the category sale, one of the two almost always applies to whatever you're buying.",
      "The stacking nuance matters: the percentage coupon typically excludes items already on sale, so the math is which mechanism beats the other per item — 40% off a category sale usually beats 25% off regular price, but on full-price staples the coupon wins. Michaels Rewards adds a slower layer: points per dollar converting to vouchers, worth having but not the main event.",
      "Where the real markdowns live: clearance endcaps and the seasonal turnover. Post-holiday clearance hits 70-80% on seasonal craft supplies, decor, and kits — timing beats couponing by a wide margin. Custom framing is its own economy: perpetual 50-70% off framing promos are real discounts off inflated list prices, and the doorbuster-grade framing sales are when to commit.",
    ],
    tips: [
      "The app coupon works on one regular-priced item — use it on the highest-ticket full-price item in the cart.",
      "Compare the coupon against the weekly category sale per item — sale price usually wins when it applies.",
      "Post-holiday clearance (70-80% off) is the deepest channel — stock craft staples then.",
      "Framing promos of 50-70% are normal — never pay list for custom framing.",
    ],
    faqs: [
      {
        q: "Does Michaels always have a coupon?",
        a: "Effectively yes — a 20-30% off one-regular-price-item coupon is perpetually available in the app and online. It excludes sale items, so compare against whatever category sale is running.",
      },
      {
        q: "Can you stack Michaels coupons?",
        a: "Generally one percentage coupon per transaction, but it can combine with different mechanism types (a coupon + a category sale on different items in the same order).",
      },
      {
        q: "When is Michaels clearance deepest?",
        a: "Post-holiday turnovers — seasonal craft and decor hit 70-80% off in the weeks after each holiday. The clearance endcaps add deeper cuts year-round.",
      },
    ],
  },

  bloomingdales: {
    slug: "bloomingdales",
    name: "Bloomingdale's",
    retailers: ["bloomingdales"],
    network: "rakuten",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "Loyallist points + the gift-card-event rhythm define the real price.",
    about: [
      "Bloomingdale's discount calendar is unusually predictable: Friends & Family events (typically 25-30% off) run several times a year, and the $25-reward-card-per-$100-spent promos create an effective 20-25% return on big buys — the catch is the reward lands as a gift card for a future visit, so it works if you shop there more than once.",
      "The free Loyallist program is the base layer: points per dollar on every purchase (boosted on Bloomingdale's cardholder days) that convert to reward certificates. Loyallists also get early access to the big sale events — which matters because sizes move fast at markdown depth. The power-of-one sale structure — one item at X% off — targets exactly the purchase you're already making.",
      "Clearance cycles are the deep end: end-of-season clearance events stack an additional percentage (often extra 25-50% off) onto already-marked ticket prices. Designer exclusions are the caveat — many luxury brands sit out promos entirely or appear only in gift-card events, which is why the reward-card promos matter: they often cover brands the percentage-off events exclude.",
    ],
    tips: [
      "Gift-card reward events often cover designer brands excluded from percentage sales — the only real discount path on those labels.",
      "Loyallist is free and early access actually matters — popular sizes clear out during preview windows.",
      "End-of-season clearance stacks extra percentages on marked-down tickets — the cheapest legitimate designer pricing.",
      "The reward-card promo only pays if you'll spend the card — factor the second visit into the deal math.",
    ],
    faqs: [
      {
        q: "When is Bloomingdale's Friends & Family sale?",
        a: "Several times a year — typically spring and fall, with a holiday-window event. Expect ~25-30% off with designer exclusions.",
      },
      {
        q: "How do Bloomingdale's gift card promos work?",
        a: "Spend a threshold (commonly $100+), receive a reward card (commonly $25) for a future purchase window. It's a deferred discount — valuable if you shop regularly, less so for one-off buys.",
      },
      {
        q: "Do designer brands go on sale at Bloomingdale's?",
        a: "Many are excluded from percentage-off events but are often included in gift-card reward promos — and end-of-season clearance reaches brands that never appear in promo codes.",
      },
    ],
  },

  saks: {
    slug: "saks",
    name: "Saks Fifth Avenue",
    retailers: ["saks"],
    network: "rakuten",
    programStatus: "joinable",
    category: "Luxury",
    tagline: "Spend-more-save-more tiers and the deepest designer clearance in the game.",
    about: [
      "Saks runs a tiered discount model rather than flat percentage sales: spend-more-save-more events (e.g. $250 off $600, $500 off $1200) reward consolidated carts — the effective rate climbs with basket size, so batching purchases into one event order beats buying piecemeal. Gift-card events ($XXX back at threshold) run on the same tier logic and frequently include brands the percentage events exclude.",
      "SaksFirst is the loyalty layer — points per dollar converting to gift cards, with double/triple-point events that stack on top of sale pricing. The free shipping and returns policy removes the shipping math that complicates comparisons at other luxury retailers.",
      "The real headline is clearance: Saks' end-of-season designer clearance reaches 60-70%+ off, and the Designer Sale events between seasons take first cuts on current-season goods. Saks OFF 5TH is the outlet channel — but note the outlet carries made-for-outlet lines alongside genuine clearance, so the main-line clearance is where verified original merchandise hits bottom price.",
    ],
    tips: [
      "Consolidate into spend-more-save-more tiers — the effective discount rate rises with cart size.",
      "Gift-card events cover designer brands excluded from percentage promos — check both event types before buying.",
      "SaksFirst points + a promo event stack — the combo is the real floor on big purchases.",
      "Main-line clearance beats OFF 5TH for verified original merchandise — the outlet mixes made-for-outlet lines.",
    ],
    faqs: [
      {
        q: "How do Saks spend-more-save-more events work?",
        a: "Tiered discounts — larger carts hit better tiers (e.g. bigger flat amounts off higher thresholds). The effective percentage rises with order size, so batch purchases into one event order.",
      },
      {
        q: "Do Saks promos apply to designer brands?",
        a: "Many luxury brands are excluded from percentage events but included in gift-card promos — and clearance reaches brands that never take codes.",
      },
      {
        q: "Is Saks OFF 5TH the same merchandise?",
        a: "Partly — OFF 5TH carries genuine main-line clearance plus made-for-outlet lines. For verified original merchandise at bottom prices, main-line Saks clearance is the better channel.",
      },
    ],
  },

  dsw: {
    slug: "dsw",
    name: "DSW",
    retailers: ["dsw"],
    network: "cj",
    programStatus: "joinable",
    category: "Shoes",
    tagline: "VIP rewards + clearance-floor markdowns — the last-10% is the easiest part.",
    about: [
      "DSW's pricing is built for the stack: the free VIP program earns points per dollar converting to $5 certificates, and its promo structure layers a percentage or dollar-off coupon on top of sale and clearance prices — a combination department stores abandoned years ago. The 20%-off-style coupons that circulate constantly apply to most clearance, which is where the effective discounts get silly.",
      "The clearance floor is organized by markdown depth — the deeper-end racks (60-70% red-line markdowns) still take the coupon on top, producing designer and athletic footwear at fraction-of-list pricing. Brand exclusions apply on coupons (the usual suspects: Nike, Adidas, UGG rotate in and out), so checking the exclusion list before planning the buy matters.",
      "VIP tiers change the math at volume: VIP Elite (unlocked by annual spend) adds free shipping with no minimum plus elevated point earnings, which matters for a store where shipping thresholds otherwise apply. Birthday discounts and surprise point-drop emails add small but real increments — DSW's model rewards the repeat customer more than the one-time coupon clipper.",
    ],
    tips: [
      "Coupons apply on clearance — the red-line markdown section plus a percentage coupon is the deepest combo.",
      "Check brand exclusions before planning — Nike/Adidas/UGG rotate in and out of coupon eligibility.",
      "VIP is free and points become $5 certificates — slow layer but it stacks on top of everything.",
      "Online-only styles + ship-to-store remove the shipping cost on small orders.",
    ],
    faqs: [
      {
        q: "Do DSW coupons work on clearance?",
        a: "Usually yes — most promo codes apply to clearance, which is where the deepest combined discounts come from. Brand exclusions still apply.",
      },
      {
        q: "Is DSW VIP worth joining?",
        a: "It's free and points convert to $5 reward certificates automatically — for anyone buying shoes occasionally it pays small but steady returns on top of coupons.",
      },
      {
        q: "What brands are excluded from DSW coupons?",
        a: "The list rotates but typically includes hot athletic and comfort brands — Nike, Adidas, UGG, Birkenstock have all been excluded at times. Check the current exclusion list in the offer terms.",
      },
    ],
  },

  american_eagle: {
    slug: "american-eagle",
    name: "American Eagle",
    retailers: ["american_eagle"],
    network: "cj",
    programStatus: "joinable",
    category: "Apparel",
    tagline: "Real Rewards stacked on perpetual 25-40% events — jeans math that actually works.",
    about: [
      "American Eagle runs a perpetual-promo model — 25-40% off events cycle continuously, so the list price is mostly fiction and the promo price is the real one. The standing plays: jeans (the core product) hit BOGO-50% and $25-30 price points during denim events, and the clearance section stacks an additional promo percentage on top in the deeper events.",
      "Real Rewards is the second layer: free membership earns points converting to $5 rewards, and members get the early-access windows that matter at this price point — popular jean sizes clear out during member preview. The jeans recycling perk (bring old jeans, get a discount + points) is a genuine extra coupon most shoppers don't know exists.",
      "Aerie (the sister brand) shares the cart and the rewards — combined orders hit free-shipping thresholds easier and promos often run across both. For timing: the deepest events are back-to-school, Black Friday week, and end-of-season clearance, but the standing 30-40% promos mean there's no bad time to buy — only a wrong way (paying full price on an excluded item, which is rare).",
    ],
    tips: [
      "Denim events (BOGO-50% or $25-30/jean) are the recurring floor — never pay full price on AE jeans.",
      "Real Rewards is free — early access windows matter because common sizes sell through during events.",
      "The jeans recycling trade-in stacks a discount + points on top of any running promo.",
      "AE + Aerie share cart and rewards — combine orders to clear shipping thresholds.",
    ],
    faqs: [
      {
        q: "How often does American Eagle have sales?",
        a: "Continuously — 25-40% off events rotate constantly. The list price is rarely the real price; denim events and clearance-stacking promos are the deeper cuts.",
      },
      {
        q: "Does AE price jeans go on sale?",
        a: "Constantly — jeans are the most-promoted category, with BOGO-50% and sub-$30 event pricing recurring throughout the year.",
      },
      {
        q: "Is Aerie included in AE promos?",
        a: "Often — the brands share the site, cart, and Real Rewards program, and many promos apply across both.",
      },
    ],
  },

  victorias_secret: {
    slug: "victorias-secret",
    name: "Victoria's Secret",
    retailers: ["victorias_secret"],
    network: "cj",
    programStatus: "joinable",
    category: "Apparel",
    tagline: "Semi-Annual is the real event — everything else is the waiting room.",
    about: [
      "Victoria's Secret pricing orbits the Semi-Annual Sale (January and June/July): bras, panties, sleepwear, and PINK drop 40-70% — it's the only time most categories hit true bottom, and the multi-buy structure (e.g. 5/$35 panties) drops further per-unit as the event progresses. Between events, the promo cadence is modest — rotate offers on specific categories rather than sitewide cuts.",
      "The multi-buy mechanics are the everyday play: panties, bras, and PINK basics price significantly lower per unit in bundle tiers than singly — the shelf price exists mainly to make the bundle look good. VS Rewards (free) earns points converting to rewards, and cardholders get early Semi-Annual access — at markdown depth, early access is the difference between your size existing or not.",
      "The non-obvious channel: online-only clearance carries deeper markdowns than most stores' floor clearance, and the final-days pattern on Semi-Annual is real — prices step down further as inventory clears, so late-window buyers get the best prices on what remains. Free-shipping thresholds and the absence of percentage-off-everything codes make bundling the dominant strategy year-round.",
    ],
    tips: [
      "Semi-Annual (Jan + Jun/Jul) is when real bottom hits — prices step down further late in the event.",
      "Multi-buy tiers are the everyday discount — per-unit panty/basics pricing is built for bundles.",
      "VS Rewards is free; cardholders get early Semi-Annual access — which decides size availability at markdown depth.",
      "Online clearance runs deeper than store racks — check it before store trips.",
    ],
    faqs: [
      {
        q: "When is the Victoria's Secret Semi-Annual Sale?",
        a: "Twice yearly — January and June/July, running several weeks. Prices step down further as the event progresses; early access goes to cardholders.",
      },
      {
        q: "Does Victoria's Secret have promo codes?",
        a: "Occasionally for shipping or specific offers, but the model is multi-buy pricing + event markdowns rather than percentage-off codes.",
      },
      {
        q: "What are the best VS deals?",
        a: "Semi-Annual Sale markdowns (40-70%) and the standing multi-buy tiers on panties and basics — bundling is almost always cheaper per unit than single items.",
      },
    ],
  },

  bath_body_works: {
    slug: "bath-body-works",
    name: "Bath & Body Works",
    retailers: ["bath_body_works"],
    network: "cj",
    programStatus: "joinable",
    category: "Personal Care",
    tagline: "Candle Day, the $4.95 body-care floor, and the stack that always applies.",
    about: [
      "Bath & Body Works runs the most predictable promo calendar in mall retail: rotating multi-buy tiers (3-wick candles 2-for, body care 3/$X-5/$X) are the standing price — nobody pays list — and the tentpoles are Candle Day (December, $9.95-ish 3-wicks), the Semi-Annual Sale (January + June, up to 75% off), and the periodic single-day $4.95 body-care events.",
      "The coupon layer is real: $10-off-$30 and 15-20% coupons distribute through the app, email, and mailers, and they apply on top of most multi-buy pricing — the stack is the standard play. The catch: coupons exclude already-doorbuster-priced items during major events, so the best use is the regular multi-buy periods where the coupon adds 20-30% effective discount.",
      "My Bath & Body Works rewards replaced the old app perks — points per dollar converting to free-product rewards, and member-exclusive pricing on some events. For the value buyer the calculus is simple: never buy 3-wicks above ~$12, never buy body care above ~$5-6, and treat everything between those floors and list as noise. Wallflowers and hand soaps hit their floors in the 5/$27 and multi-buy structures respectively.",
    ],
    tips: [
      "Never pay list — multi-buy tiers are the standing price; coupons stack on top of them outside doorbuster events.",
      "Candle Day (December) and Semi-Annual (Jan + Jun) are the two real floors for candles and seasonal items.",
      "$4.95-ish body-care flash events recur — that's the unit-price floor on lotions, washes, and mists.",
      "Check the app before checkout — the circulating coupon almost always beats whatever the current promo is.",
    ],
    faqs: [
      {
        q: "When is Bath & Body Works Candle Day?",
        a: "Early December annually — 3-wick candles drop to roughly $9.95 (from ~$25 list). It's the single deepest candle event of the year.",
      },
      {
        q: "Do Bath & Body Works coupons stack with sales?",
        a: "On most multi-buy pricing, yes — a $10-off-$30 or percentage coupon applies on top. Major doorbuster events (Candle Day) typically exclude coupons since the pricing is already floored.",
      },
      {
        q: "What's a good price on Bath & Body Works products?",
        a: "Floors to know: 3-wick candles ~$10-12, body care ~$5-6, hand soaps in multi-buy ~$3-4, Wallflowers ~5/$27. Anything above that is the markup layer.",
      },
    ],
  },

  old_navy: {
    slug: "old-navy",
    name: "Old Navy",
    retailers: ["old_navy"],
    network: "impact",
    programStatus: "joinable",
    category: "Apparel",
    tagline: "The 40-50% event is the everyday price — clearance takes it under wholesale.",
    about: [
      "Old Navy's list price is pure fiction — 40-50%-off-sitewide events run so continuously that the real model is 'find out what's excluded this week.' The pattern that matters: the deepest sitewide events (50%+ and the famous $1 flip-flop / $5-8 tee days) cluster around holidays and season changes, and promo codes at this tier almost never stack — the event price IS the price.",
      "The clearance section is where the math gets extreme: markdowns on markdowns push basics to $3-8 and kids' items lower, and the periodic 'extra 30-50% off clearance' codes do stack on clearance tickets — the single best per-dollar pricing in mall retail. Old Navy Rewards (the free tier of the shared Gap Inc. program) earns points converting to rewards across Gap, Old Navy, Banana Republic, and Athleta — one wallet, four brands.",
      "Categories to know: denim and activewear hit reliable event floors ($10-15 kids jeans, $12-20 adult), the uniform/basics lines are engineered for the multi-buy shopper, and the seasonal preview markdowns mean 'new' items get their first cut within weeks. The everyday trap is the excluded-brand rack — a small slice of premium collab items sits out promos, but it's a tiny fraction of the floor.",
    ],
    tips: [
      "Never buy outside a 40-50% event — another one always starts within days.",
      "Extra-percentage-off-clearance codes stack on clearance tickets — sub-$5 basics are routine.",
      "Old Navy Rewards works across all Gap Inc. brands — points earned anywhere redeem everywhere.",
      "Kids' denim and uniform items hit $10-15 floors every season — stock up during those events.",
    ],
    faqs: [
      {
        q: "How often is Old Navy 50% off?",
        a: "Roughly monthly around holidays and season turns, with 40% events nearly continuous. Full price exists mostly to anchor the promo price.",
      },
      {
        q: "Do Old Navy codes work on clearance?",
        a: "Sitewide-event pricing usually applies automatically to regular merchandise; separate 'extra % off clearance' codes run periodically and DO stack on clearance tickets — the deepest channel.",
      },
      {
        q: "Is Old Navy Rewards the same as Gap's?",
        a: "Yes — one program covers Gap, Old Navy, Banana Republic, and Athleta, with points redeemable across all four.",
      },
    ],
  },

  adobe: {
    slug: "adobe",
    name: "Adobe",
    retailers: ["adobe"],
    network: "impact",
    programStatus: "joinable",
    category: "Software",
    tagline: "Student pricing, annual-vs-monthly math, and the cancellation-retention game.",
    about: [
      "Adobe's pricing model is subscription-only — the deals live in plan structure, not coupon codes. The big levers: student/teacher pricing (~60% off Creative Cloud All Apps — the deepest legitimate discount Adobe offers), annual-prepaid plans (meaningfully cheaper than monthly-billed annual or true monthly), and the Black Friday window, when All Apps typically drops to its yearly floor.",
      "The retention discount is the insider play: initiating cancellation on an annual plan surfaces retention offers — frequently several months free or a discounted rate — because churn prevention is priced into Adobe's model. It's the only 'coupon' Adobe effectively honors for existing subscribers, and it refreshes: the offer typically reappears at each billing cycle's cancellation attempt.",
      "Per-app plans vs All Apps is the other math: if you use 3+ apps, All Apps wins; one or two apps, single-app plans undercut it. Free-tier options are real now too — Express, Acrobat Reader's edit-lite features, and the Firefly credits included with paid tiers cover light use without a subscription. For photography specifically, the Photography plan (Lightroom + Photoshop, ~$20/mo) is priced below buying the two apps separately — deliberately, to anchor the creative segment.",
    ],
    tips: [
      "Student/teacher verification is the deepest legit discount (~60% off All Apps) — check eligibility first.",
      "Start a cancellation to surface retention offers — months-free or discounted rates are standard playbook.",
      "Photography plan (~$20/mo for Lightroom+Photoshop) beats buying either app alone.",
      "Black Friday is the annual floor on All Apps — time new subscriptions or plan switches for it.",
    ],
    faqs: [
      {
        q: "Does Adobe ever discount Creative Cloud?",
        a: "Yes — Black Friday is the reliable annual floor, plus perpetual ~60% student/teacher pricing. Existing subscribers can surface retention discounts by initiating cancellation.",
      },
      {
        q: "Is it cheaper to pay Adobe annually?",
        a: "Annual-prepaid is the cheapest tier; annual billed monthly costs more; true month-to-month is the priciest — the spread is meaningful over a year.",
      },
      {
        q: "Can I use Adobe apps free?",
        a: "Partially — Express, Acrobat Reader, and Firefly's free credits cover light use. Full desktop apps require a subscription; free trials run 7 days.",
      },
    ],
  },

  nordvpn: {
    slug: "nordvpn",
    name: "NordVPN",
    retailers: ["nordvpn"],
    network: "impact",
    programStatus: "joinable",
    category: "Software",
    tagline: "The 2-year promotional rate is the only real price — ignore everything else.",
    about: [
      "NordVPN's pricing page is a perpetual 'sale' — the banner always shows 60-75% off, and that's because the promotional 2-year rate IS the product's real price; the monthly and 1-year tiers exist to anchor it. The actual variance is small: event windows (Black Friday, anniversary) shave a few more dollars or add bonus months, but the difference between a good day and a bad day is ~10%, not the advertised 70%.",
      "Plan tiers are where the real choice lives: Basic/Standard covers the VPN itself, while Plus and Complete bundle the password manager, cloud storage, and threat protection — useful but often replicated by tools you already have. The honest assessment for most buyers: the base tier at the 2-year rate is the product; the bundles are convenience pricing.",
      "The renewal trap is the thing to know: promotional pricing applies to the FIRST term only — renewals bill at the full standard rate, which is dramatically higher. The standard play is a new account at the next promo window or negotiating with support at renewal (retention discounts exist). The 30-day money-back guarantee is real and no-questions — effectively a free trial that requires a card.",
    ],
    tips: [
      "Only the 2-year promo rate is real — monthly/1-year pricing exists to anchor it.",
      "Renewal bills at full price — set a calendar reminder; a new promo-term account or a retention ask beats auto-renew by a wide margin.",
      "Base tier covers the VPN; the Plus/Complete bundles are convenience add-ons you may already own elsewhere.",
      "The 30-day guarantee is honored — it's the de-facto free trial.",
    ],
    faqs: [
      {
        q: "Is NordVPN always 70% off?",
        a: "Functionally yes — the banner is perpetual because the promo rate is the real price. Genuine variance between event windows is small (~10%); Black Friday is the modest true floor.",
      },
      {
        q: "Does NordVPN auto-renew at the sale price?",
        a: "No — renewal bills at standard rate, significantly higher. Disable auto-renew or plan a fresh promo-term signup; support retention offers exist if you ask.",
      },
      {
        q: "Which NordVPN plan is worth it?",
        a: "Standard/Basic at the 2-year rate for most users — Plus and Complete bundle a password manager and cloud storage that many buyers already have.",
      },
    ],
  },

  hellofresh: {
    slug: "hellofresh",
    name: "HelloFresh",
    retailers: ["hellofresh"],
    network: "impact",
    programStatus: "joinable",
    category: "Meal Kit",
    tagline: "The intro offer is the product's true price — churn-and-return is the meta-strategy.",
    about: [
      "HelloFresh's economics are built on acquisition discounts: the intro offer (commonly ~50-65% off first box plus free-shipping or free-item add-ons across the first month) is the only price worth paying, and the company knows it — retention offers chase cancelled subscribers almost immediately. The realistic play is treat it as a promotional product: subscribe at the deep intro rate, evaluate honestly, and cancel before full price hits.",
      "The comeback offers are the second act — win-back emails arrive within weeks of cancellation with discounts rivaling the intro rate (often 'up to 60% off across boxes'). Cycling between new-customer and win-back promos across the meal-kit category (HelloFresh, Factor, EveryPlate — all the same parent) is the established value strategy; brand loyalty is strictly penalized by full-price billing.",
      "Within the subscription itself, the levers are box size and premium meals: per-serving cost drops meaningfully at 4-serving/5-meal scale, while 'premium' recipes carry per-serving surcharges that quietly double a box's effective cost. Skipping weeks is free and unlimited — useful both for vacations and for slowing the burn rate between promos.",
    ],
    tips: [
      "The intro offer is the real price — cancelling before full-rate billing is the expected move, not a hack.",
      "Win-back offers rival intro pricing within weeks — churn-and-return beats continuous subscription.",
      "Larger plans drop per-serving cost; 'premium' recipe surcharges are the hidden markup to avoid.",
      "Skip-weeks is unlimited — use it to stretch promo pricing across more time.",
    ],
    faqs: [
      {
        q: "What's the best HelloFresh deal?",
        a: "The new-customer intro (typically 50-65% off the first box plus freebies across the first weeks). Win-back offers after cancelling approach the same depth.",
      },
      {
        q: "Can you pause HelloFresh instead of cancelling?",
        a: "Yes — weeks can be skipped indefinitely at no charge. But cancellation triggers win-back promos that pausing doesn't, so cancelling usually prices better.",
      },
      {
        q: "Are HelloFresh premium meals worth it?",
        a: "They carry per-serving surcharges that can double a meal's effective cost — occasionally fine for special occasions, but they undermine the meal-kit value equation.",
      },
    ],
  },

  doordash: {
    slug: "doordash",
    name: "DoorDash",
    retailers: ["doordash"],
    network: "impact",
    programStatus: "joinable",
    category: "Delivery",
    tagline: "DashPass is the floor — the menu markup is the part nobody quotes.",
    about: [
      "DoorDash's cost structure has three layers most users conflate: delivery fees (what DashPass removes), service fees (percentage-based, partially reduced by DashPass), and menu markup — restaurant prices inside the app frequently run 15-30% above the restaurant's own menu. The real deal-hunting is comparing the cart total against pickup or the restaurant's direct ordering channel; on many orders the 'free delivery' still loses to a phone call and a ten-minute drive.",
      "DashPass (the subscription) pays for itself at roughly 2-3 orders/month on delivery-fee savings alone — and periodic promos (free months, student pricing, bundled trials through card perks like Chase) make the breakeven even easier. The pick-up option inside the app earns order credits and skips delivery fees entirely — an underused middle path.",
      "Promo economics: the circulating 'X% off up to $Y' codes mostly target new or lapsed users — existing-account promo availability is sparse and targeted. The realistic discount channels for regulars: DashPass, the rotating restaurant-funded promos (specific chains subsidize discounts), and comparing the same cart across DoorDash/Uber Eats/Grubhub since restaurant-exclusive promos vary by platform.",
    ],
    tips: [
      "Check the restaurant's own menu price first — in-app markups of 15-30% are common and no promo fixes them.",
      "DashPass breaks even around 2-3 orders/month; card-perk and student promos often cover it free.",
      "In-app pickup earns credits and skips delivery fees — underused middle option.",
      "Compare the identical cart across delivery apps — restaurant-funded promos differ per platform.",
    ],
    faqs: [
      {
        q: "Is DashPass worth it?",
        a: "At 2-3+ orders a month, yes — delivery-fee savings alone cover the subscription, and it also reduces service fees. Frequent card/student promos make it free or cheap to try.",
      },
      {
        q: "Do DoorDash promo codes work for existing users?",
        a: "Rarely — most codes target new or lapsed accounts. Existing users' discounts come from DashPass and rotating restaurant-funded offers.",
      },
      {
        q: "Are DoorDash prices the same as the restaurant's?",
        a: "Often not — many restaurants mark up in-app menus 15-30% over their own prices. Comparing against the restaurant's direct channel is the real savings move.",
      },
    ],
  },

  expedia: {
    slug: "expedia",
    name: "Expedia",
    retailers: ["expedia"],
    network: "cj",
    programStatus: "joinable",
    category: "Travel",
    tagline: "One Key cash + package bundling — the bundle discount is real, the 'deals' aren't always.",
    about: [
      "Expedia's deal layer is One Key — the unified rewards program across Expedia, Hotels.com, and Vrbo: OneKeyCash earns ~2% back on most bookings (higher on app bookings and member-tier boosts) and spends like cash on future travel. Member prices — the logged-in rates that knock 10%+ off participating hotels — are the immediate value: creating a free account reprices a meaningful share of hotel inventory instantly.",
      "The bundle play is the structural discount: flight+hotel packages price below the components booked separately because Expedia subsidizes the package from margin — genuine savings of 10-30% on the hotel portion are common. The honest caveat: 'deal' badges on Expedia compare against flexible rack rates that nobody pays — verify the hotel's direct rate and a meta-search before trusting the tag.",
      "Price-tracking and refundable-booking strategy matter more here than coupons: most rates are refundable until close-in dates, so the play is book refundable early, re-check prices, cancel-and-rebook if rates drop — the platform's free-cancellation inventory makes this routine. App-exclusives and the periodic member-sale events (seasonal) stack on OneKeyCash for the real compounding.",
    ],
    tips: [
      "Member prices (free account) cut 10%+ on many hotels instantly — always book logged in.",
      "Flight+hotel bundles genuinely undercut separate bookings — the package discount is subsidized, not fictional.",
      "Book refundable early, re-check rates, cancel-and-rebook on drops — the platform's own inventory makes it routine.",
      "Ignore 'deal' badges — compare against the hotel's direct rate and a meta-search first.",
    ],
    faqs: [
      {
        q: "Is Expedia One Key worth it?",
        a: "It's free — OneKeyCash (~2% back, more via app/member tiers) spends like cash across Expedia, Hotels.com, and Vrbo, and member prices alone justify the account.",
      },
      {
        q: "Do Expedia packages actually save money?",
        a: "Usually yes — flight+hotel bundles carry a subsidized discount, commonly 10-30% off the hotel portion versus booking separately.",
      },
      {
        q: "Are Expedia 'deal' prices real discounts?",
        a: "Sometimes — they compare against high reference rates. Verify against the hotel's own site and a meta-search before treating the badge as a bargain.",
      },
    ],
  },

  crocs: {
    slug: "crocs",
    name: "Crocs",
    retailers: ["crocs"],
    network: "cj",
    programStatus: "joinable",
    category: "Shoes",
    tagline: "2-for events, outlet channel, and the Jibbitz accessory markup to dodge.",
    about: [
      "Crocs' promo model is event-driven rather than code-driven: the recurring multi-buy events (2/$XX on classics, percentage-off select styles) and the periodic sitewide 20-30% events are where real pricing lives — list price on the site is the anchor, not the ask. The Crocs Club (free) adds a standing discount layer and early access to collab drops — which is the point: limited collabs sell out at retail, while classic styles are perpetually discounted somewhere.",
      "The outlet channel (Crocs' own outlet stores and the online clearance) carries genuine previous-season and colorway markdowns at 30-50% — Jibbitz charms included, which matters because the charms carry the highest markup in the catalog relative to cost. Clearance events add extra percentages on top of outlet tickets periodically.",
      "Third-party retail is the arbitrage surface: Crocs distributes widely (Amazon, DSW, Famous Footwear, Kohl's), and the same classic clog floats $5-15 between channels on any given day — the brand's own site isn't usually the floor on core styles. What the site IS the floor on: new releases, collabs, and sizes/colors that third parties never stock — plus the multi-buy promos that don't exist elsewhere.",
    ],
    tips: [
      "Multi-buy and sitewide events are the real price — full price on classics is the anchor, not the ask.",
      "Cross-check Amazon/DSW/Kohl's on classic styles — third parties routinely beat the brand site's price.",
      "Jibbitz carry outsized markup — buy them in outlet/clearance or bundled promos, not list.",
      "Collab drops and new releases are the exception — those are retail-or-nothing and sell through.",
    ],
    faqs: [
      {
        q: "Do Crocs go on sale?",
        a: "Constantly — sitewide events, multi-buy offers on classics, and the outlet channel all discount regularly. Only new collabs reliably sell at full retail.",
      },
      {
        q: "Where are Crocs cheapest?",
        a: "For classic styles, cross-shop the brand site against Amazon, DSW, and Kohl's — pricing floats between channels. For new releases and collabs, the brand site is the only reliable source.",
      },
      {
        q: "Are Jibbitz worth buying?",
        a: "At clearance/outlet pricing, sure — but they carry the catalog's highest markup relative to cost, so avoid list price.",
      },
    ],
  },

};

export const MERCHANT_SLUGS = Object.values(MERCHANTS).map((m) => m.slug);

export function getMerchant(slug: string): Merchant | undefined {
  return Object.values(MERCHANTS).find((m) => m.slug === slug);
}
