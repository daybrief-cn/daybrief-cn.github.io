'use strict';
// All choices are local. The published issue and its editorial order stay intact.
const Brief = (() => {
 const subjects = {
  '实习就业': /双选会|见习|招聘|毕业生|就业|求职|实习|校招|招录/,
  '考试考证': /考试|考研|研考|研招|高考|中考|报名|准考证|招生|考生|资格证|选调生/,
  '财税报销': /会计|财政|税务|抵扣|发票|报销|个税|税费|纳税|退税|增值税|审计/,
  '交通出行': /出行|通车|交通|地铁|铁路|列车|公交|车站|高铁|航班|公路|高速|机场|通航|火车票/,
  '民生服务': /医保|养老|租赁|公积金|社保|住房|消费纠纷|就医|食品安全|用电|供暖|补贴|托育|复课/,
  '经营政策': /市场监管|营商|外资|通关|企业|民营|用工|中小微|经营|自贸港|行业标准|个体工商/,
  '科技数码': /人工智能|芯片|科技|机器人|航空航天|航天|AI\b|手机|数码|智能设备/i,
  '影视综艺': /剧集|电视剧|新剧|开播|电影|票房|定档|上映|综艺|晚会|春晚|跨年|演唱会|音乐节|影院|影视|剧场|舞台剧/,
  '体育赛事': /联赛|锦标赛|全运会|奥运|赛季|世界杯|决赛|夺冠|篮球|乒乓球|排球|足球|马拉松|大冬会/,
  '周末休闲': /文旅|周末|景区|公园|博物馆|图书馆|艺术展|展览|花海|观赏|旅游|休闲|冰雪旅游|风光|水杉/
 };
 const interests = ['影视综艺','体育赛事','周末休闲'];
 const hints = {
  '学生':['实习就业','考试考证'], '上班族':['交通出行','民生服务'], '家长':['民生服务'],
  '自由职业者':['财税报销','实习就业'], '个体户':['经营政策','财税报销'], '企业主':['经营政策','财税报销'],
  '公务员和事业单位人员':['经营政策','民生服务'], '老年人':['民生服务'],'车主':[]
 };
 const roles = {
  '学生':/大学生|高校|奖学金|校园|学费/,'家长':/中小学|孩子|儿童|少年|托管|托育/,
  '农民':/三农|农业|农民|农村|粮食|种植|果蔬/, '投资者':/股市|证券|资本市场|央行|融资|金融|货币政策|财政货币|利率/,
  '租房和购房者':/租房|房租|租赁|房贷|住房|房地产|公积金|购房/,'车主':/汽车|车主|停车|充电桩|车辆|机动车|车多|限行|油价/,
  '企业主':/营商|企业|用工|外资|经营/, '个体户':/经营|商户|个体工商|商家|外卖/, '老年人':/老人|高龄|养老|退休|老年/, '公务员和事业单位人员':/实施意见|公开征求|管理办法|人事|事业单位/
 };
 const topics = Object.keys(subjects);
 const clean = (str, n) => typeof str==='string' ? str.trim().slice(0,n) : '';
 function profile(input, names, legacy) {
  const unique = (list, allowed) => Array.isArray(list)?[...new Set(list.filter(v=>allowed.includes(v)))]:[];
  return {city:clean(input?.city,16), keyword:clean(input?.keyword,24), topics:unique(input?.topics,topics).slice(0,3),
   people:unique(input?.people??legacy,names)};
 }
 function labels(p){return [p.city,p.keyword,...p.topics,...p.people].filter(Boolean)}
 const validURL=s=>/^https?:\/\//i.test(s||'');
 function asNotice(n, today) {
  if(!/^[a-z0-9-]+$/.test(n?.id)||!topics.includes(n.topic)||!Array.isArray(n.versions))return null;
  const versions=n.versions.filter(v=>v?.date<=today && validURL(v.url) && v.title && Array.isArray(v.tasks));
  const v=versions.at(-1);
  if(!v)return null;
  return {id:'notice-'+n.id, notice:true, title:v.title,scope:n.scope,category:n.topic,area:n.area,
   topics:[n.topic,...(n.also||[])],art:n.art,summary:v.summary,until:n.until,ended:!!n.until&&n.until<today,
   versions,tasks:v.tasks,sources:[{platform:v.publisher,url:v.url,published:v.date}],last_seen:v.date};
 }
 function match(e,p) {
  const title=e.title+' '+(e.original||'');
  const text=[title,e.scope,e.summary,e.area,...(e.tasks||[])].join(' ');
  const city=p.city.replace(/(市|省)$/,'')||p.city;
  const inProvince=e.area==='浙江'&&['杭州','宁波','温州','嘉兴','湖州','绍兴','金华','衢州','舟山','台州','丽水'].includes(city);
  const local=city&&(text.includes(city)||inProvince);
  const keyword=p.keyword&&text.toLowerCase().includes(p.keyword.toLowerCase());
  const hits=p.topics.filter(t=>e.notice?e.topics.includes(t):subjects[t].test(title));
  const direct=hits.includes(e.category)?e.category:hits[0];
  const role=p.people.find(a=>roles[a]?.test(title));
  const audience=p.people.find(a=>e.audience?.includes(a));
  const implied=p.people.flatMap(a=>hints[a]||[]).find(t=>subjects[t].test(title));
  const useRole=!p.topics.length&&!keyword;
  const studentJob=e.notice&&e.category==='实习就业'&&p.people.includes('学生');
  // A job title cannot establish that someone is a candidate for a particular exam.
  const suggested=useRole?(e.notice?(studentJob?'实习就业':''):role||implied||audience):'';
  let reason=keyword?p.keyword:local?(inProvince?'浙江':city):direct||suggested||'';
  if(e.area&&!local&&!keyword&&city)reason='';
  if(e.notice&&e.category==='考试考证'&&!direct&&!keyword)reason='';
  if(e.notice&&e.category==='财税报销'&&direct==='交通出行'&&!keyword&&!local)reason='';
  const roleBoost=useRole?(role?32:0)+(audience?10:0)+(implied?8:0)+(studentJob?25:0):0;
  const score=!reason?0:(keyword?180:0)+(local?90:0)+(direct?60-p.topics.indexOf(direct)*5:0)
    +roleBoost+(e.notice?24:0)+(e.notice&&direct===e.category?8:0);
  return {reason,score};
 }
 function cluster(e){
  const title=e.title;
  if(e.notice||e.id?.startsWith('public-'))return e.sources[0].url;
  if(/(?:会宁|甘肃).*(?:震|救灾|抗震)/.test(title))return '会宁震后';
  if(/G20|二十国集团|迈阿密/.test(title))return 'G20';
  if(/海南.*(?:自贸|封关|自由贸易港)|封关一周/.test(title))return '海南自贸';
  return title.replace(/[\p{P}\s]/gu,'').toLowerCase();
 }
 function usable(e){
  return !!(e.title && (e.deck||e.summary) && validURL(e.sources?.[0]?.url)
    && (e.notice||e.id?.startsWith('public-')||['央视网','新华网','中国军网','中国政府网'].includes(e.sources[0].platform)));
 }
 function select(top,events,notices,p,updates=[]){
  const all=[...notices.filter(e=>!e.ended),...events].filter(usable);
  const ranks=all.map(e=>({e,...match(e,p)})).filter(o=>o.score).sort((a,b)=>b.score-a.score);
  const picked=[],seen=new Set(),reasons=new Map();
  function add(e,reason){
   if(!e||reasons.has(e.id)||seen.has(cluster(e))||picked.length===10)return false;
   seen.add(cluster(e));picked.push(e);reasons.set(e.id,reason);
   return true;
  }
  // Reserve common headlines. A time-sensitive safety warning stays first.
  const main=[];
  for(const e of top){
   if(main.length===3)break;
   if(!main.some(row=>cluster(row)===cluster(e)))main.push(e);
  }
  if(/紧急|红色预警|避险|撤离|停课|疏散|紧急救援/.test(main[0]?.title||''))add(main[0],'公共提醒');
  for(const e of updates.slice(0,2))add(e,'有进展');
  const active=ranks.filter(x=>!interests.includes(x.reason));
  const light=ranks.filter(x=>interests.includes(x.reason));
  const chosenTopics=new Set();
  function byTopic(list,max){
   let count=0;
   for(const {e,reason} of list){
    if(count===max)break;
    if(!chosenTopics.has(reason)&&add(e,reason)){chosenTopics.add(reason);count++}
   }
   for(const {e,reason} of list){
    if(count===max)break;
    if(add(e,reason))count++;
   }
  }
  byTopic(active,3);
  if(light.length)byTopic(light,1);
  for(const e of main)add(e,'');
  byTopic(light,1);
  if(!active.length){
   byTopic(all.filter(e=>!e.notice&&subjects['民生服务'].test(e.title)).map(e=>({e,reason:'民生'})),2);
  }
  // Include sourced culture and leisure beyond the top rankings, never gossip from a popularity board.
  if(!light.length&&!p.topics.some(t=>interests.includes(t))){
   byTopic(all.filter(e=>!e.notice&&interests.some(t=>subjects[t].test(e.title))).map(e=>({e,reason:'轻松读'})),1);
  }
  const rest=all.filter(e=>!e.notice&&!interests.some(t=>subjects[t].test(e.title)));
  for(const e of [...top,...rest.filter(e=>topics.slice(0,7).some(t=>subjects[t].test(e.title)))])add(e,'');
  const related=ranks.filter((x,i)=>x.e.notice||ranks.findIndex(y=>cluster(y.e)===cluster(x.e))===i).slice(0,10);
  return {picked,reasons,related};
 }
 function stamp(h){return h.date+(h.slot==='noon'?'-0':'-1')}
 function version(e) {
  if(e.notice)return e.versions.length;
  return stamp(e.history?.at(-1)||{date:e.last_seen});
 }
 // Only carry a check mark through revisions in which that exact instruction survived.
 function retainedTasks(e,row){
  if(!e.notice||!Array.isArray(row?.tasks))return [];
  return e.tasks.filter(t=>row.tasks.includes(t)&&e.versions.slice(row.taskVersion??row.version).every(v=>v.tasks.includes(t)));
 }
 function differences(e,since) {
  if(!e||since==null)return [];
  if(e.notice)return e.versions.slice(since).filter(v=>v.change?.trim());
  const known=new Set(),changes=[];
  for(const step of e.history||[]){
   const update=step.update?.trim();
   if(update&&stamp(step)>since&&validURL(step.source)&&!known.has(update))changes.push(step);
   if(update)known.add(update);
   if(step.summary)known.add(step.summary.trim());
  }
  return changes;
 }
 return {topics,interests,profile,labels,asNotice,match,select,version,differences,stamp,retainedTasks};
})();
if(typeof module!=='undefined')module.exports=Brief;
