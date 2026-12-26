$ErrorActionPreference='Stop'
$voice=New-Object -ComObject SAPI.SpVoice
$zh = $voice.GetVoices('Language=804')
$voice.Voice=$zh.Item(0)
$voice.Rate=-2
$i=0
foreach($t in @('第一章，山间来信。清晨，山谷还裹着一层薄雾。小满打开窗，发现窗台上停着一只湿漉漉的燕子。它的脚边，竟然系着一张小小的纸条。纸条上只有一句话：请在太阳落山之前，到山顶的老邮局来。','第二章，老邮局。小满沿着石阶走了很久。草丛里传来熟悉的虫鸣，石头缝里有细细的水流。等他到达山顶，红色的木门正好缓缓打开。门口坐着一位白发老人，怀里抱着一本厚厚的地图册。','第三章，回声。老人指着地图上的一条蓝线，轻声说，每一封寄往山谷的信，都会沿着这条河找到自己的家。小满低下头，听见远处的流水声里，有人轻轻叫出了他的名字。')){
 $i++
 $stream=New-Object -ComObject SAPI.SpFileStream
 $stream.Open((Join-Path $PSScriptRoot "../audio-web/public/audio/$i.wav"),3,$false)
 $voice.AudioOutputStream=$stream
 $voice.Speak($t) | Out-Null
 $stream.Close()
}
