'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const Scenes=require('../js/scenes.js');

const samples={
 park:'滨江文体公园开放，球场和剧场可以预约',
 sport:'校园足球联赛进入决赛',
 theater:'市体育场周六举办演唱会',
 winterSport:'大冬会志愿服务进入冲刺阶段',
 delivery:'会宁震区转运物资保障群众过冬',
 rescue:'甘肃会宁宁夏西吉震区降雪，武警官兵冒寒持续救援',
 snow:'交通运输部启动低温雨雪冰冻防御响应',
 power:'山区输电线路覆冰',
 river:'河堤修复后恢复通行',
 rail:'替同事在 12306 买票，购票人也能代开发票',
 school:'震区中小学恢复线下教学',
 campus:'2027 届校招，别漏看院系专场',
 study:'浙江研考文具清单发布，统考科目不能用计算器',
 city:'完善住房租赁体系',
 clinic:'织密基层医疗网，优化就医第一站',
 summit:'二十国集团领导人峰会闭幕',
 community:'社区服务中心开放',policy:'国务院发布新条例',tech:'量子计算取得新突破',
 landscape:'公布第三批名单'
};

test('按事件选景，旧版配图、身份和来源不能替代标题',()=>{
 for(const [name,title] of Object.entries(samples)){
  const story={title,art:'relief',audience:['学生'],sources:[{platform:'教育部'}]};
  assert.equal(Scenes.choose(story),name,title);
 }
 assert.equal(Scenes.choose({title:'报名安排公布',original:'初级会计考试报名安排公布'}),'study');
 assert.equal(Scenes.choose({title:'首批已抵达',summary:'震区收到各地转运的救灾物资'}),'delivery');
 assert.equal(Scenes.choose({title:samples.rescue,summary:'救援队还在转运物资'}),'rescue');
});

test('没有明确场景时避免暗示已发生灾害、运送或铁路出行',()=>{
 for(const title of ['海上救援进展','学校举办防灾演练','地震科普进社区','交通出行提示','物资价格变化']){
  assert.equal(Scenes.choose({title}),'landscape',title);
 }
 assert.equal(Scenes.choose({title:'篮球城市联赛'}),'park');
 assert.equal(Scenes.choose({title:'冬季实习双选会新增线上面试'}),'campus');
 assert.equal(Scenes.choose({title:'物资送到石溪镇'}),'delivery');
 assert.notEqual(Scenes.choose({title:'救灾物资储备标准修订'}),'delivery');
 assert.match(Scenes.render('delivery',{title:'为灾区转运物资'}),/data-sky="valley"/);
 assert.match(Scenes.render('delivery',{title:samples.delivery}),/data-sky="winter"/);
});

test('栏目兜底，优先匹配具体新闻，不能把受众当成新闻类型',()=>{
 for(const [category,sub,expected] of [
  ['国家政策','','policy'],['学生','','campus'],['社会热点','民生','community'],['民生','','community'],
  ['国家政策','教育与人才','campus'],['科技与AI','','tech'],['娱乐','影视','theater'],['其他','','landscape']
 ])assert.equal(Scenes.choose({title:'最新安排公布',category,sub,audience:['学生']}),expected);
 assert.equal(Scenes.choose({title:'国家粮食和物资储备局向皖鄂湘增调5万件中央救灾物资',category:'国家政策'}),'delivery');
 assert.equal(Scenes.choose({title:'救灾物资储备标准修订',category:'社会热点'}),'policy');
 assert.equal(Scenes.choose({title:'校车到达学校',category:'社会热点'}),'school');
 assert.equal(Scenes.choose({title:'生活服务台 | 流感季来袭，请查收这份科学防护指南',category:'国家政策'}),'clinic');
});

test('每幅插画等比例缩放，渐变在同页独立且无悬空引用',()=>{
 const seen=new Set();
 for(const name of Object.keys(samples)){
  const svg=Scenes.render(name,{title:samples[name]});
  assert.match(svg,/viewBox="0 0 1000 386"/);
  assert.match(svg,/aria-label="[^"]+插图"/);
  assert.doesNotMatch(svg,/undefined|NaN|<image\b/);
  const ids=[...svg.matchAll(/ id="([^"]+)"/g)].map(m=>m[1]);
  assert.ok(ids.length>0);
  for(const id of ids){assert.ok(!seen.has(id));seen.add(id)}
  for(const [,ref] of svg.matchAll(/url\(#([^)]+)\)/g))assert.ok(ids.includes(ref));
 }
});
