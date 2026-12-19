#include "AftertoneInteractable.h"
#include "AftertoneClinic.h"
#include "AftertoneStorySubsystem.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"

AAftertoneInteractableActor::AAftertoneInteractableActor()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    PrimaryMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryMesh"));
    PrimaryMesh->SetupAttachment(Root);
    PrimaryMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));

    SecondaryMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryMesh"));
    SecondaryMesh->SetupAttachment(PrimaryMesh);
    SecondaryMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    FocusVolume = CreateDefaultSubobject<UBoxComponent>(TEXT("FocusVolume"));
    FocusVolume->SetupAttachment(Root);
    FocusVolume->SetBoxExtent(FVector(40.f, 40.f, 40.f));
    FocusVolume->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    FocusVolume->SetCollisionResponseToAllChannels(ECR_Ignore);
    FocusVolume->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

    StatusLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("StatusLight"));
    StatusLight->SetupAttachment(Root);
    StatusLight->SetIntensity(0.f);
    StatusLight->SetAttenuationRadius(200.f);
    StatusLight->SetCastShadows(false);
}

void AAftertoneInteractableActor::BeginPlay()
{
    Super::BeginPlay();
    if (PrimaryMesh)
    {
        PrimaryClosedRelLoc = PrimaryMesh->GetRelativeLocation();
    }

    if (bIsDoor && PrimaryMesh)
    {
        const TArray<FName> SlotNames = PrimaryMesh->GetMaterialSlotNames();
        for (int32 i = 0; i < SlotNames.Num(); ++i)
        {
            const FName SlotName = SlotNames[i];
            if (SlotName.ToString().Contains(TEXT("LED"), ESearchCase::IgnoreCase) ||
                SlotName.ToString().Contains(TEXT("Status"), ESearchCase::IgnoreCase))
            {
                DynamicLedMat = PrimaryMesh->CreateAndSetMaterialInstanceDynamic(i);
                break;
            }
        }
    }

    if (UGameInstance* GI = GetGameInstance())
    {
        if (const UAftertoneStorySubsystem* Story = GI->GetSubsystem<UAftertoneStorySubsystem>())
        {
            RefreshVisualState(Story, false, true);
        }
    }
}

void AAftertoneInteractableActor::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    bool bStillActive = false;

    if (StatusLightPulseTimer > 0.f)
    {
        StatusLightPulseTimer = FMath::Max(0.f, StatusLightPulseTimer - DeltaSeconds);
        if (StatusLight)
        {
            const float PulseEnv = FMath::Clamp(StatusLightPulseTimer / 0.85f, 0.f, 1.f);
            const float Flick = 0.5f + 0.5f * FMath::Sin(StatusLightPulseTimer * 28.f);
            StatusLight->SetIntensity(BaseStatusLightIntensity + 260.f * PulseEnv * (0.65f + 0.35f * Flick));
        }
        if (StatusLightPulseTimer > 0.f)
        {
            bStillActive = true;
        }
        else if (StatusLight)
        {
            StatusLight->SetIntensity(BaseStatusLightIntensity);
        }
    }

    if (bSlideOpenWhenUnlocked && PrimaryMesh)
    {
        if (DoorUnlockDelaySec > 0.f)
        {
            DoorUnlockDelaySec = FMath::Max(0.f, DoorUnlockDelaySec - DeltaSeconds);
            bStillActive = true;
            if (DoorUnlockDelaySec <= 0.f && bDoorSlideTargetOpen && !bPlayedSlideHiss)
            {
                bPlayedSlideHiss = true;
                if (!CachedSlideHissSfx)
                {
                    CachedSlideHissSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/V23/Audio/sfx_airlock_seal"));
                }
                if (CachedSlideHissSfx)
                {
                    float SfxGain = 1.0f;
                    if (APawn* PlayerPawn = UGameplayStatics::GetPlayerPawn(this, 0))
                    {
                        if (AAftertoneClinicCharacter* PlayerChar = Cast<AAftertoneClinicCharacter>(PlayerPawn))
                        {
                            SfxGain = PlayerChar->GetEffectiveSfxGain();
                        }
                    }
                    const float Vol = 0.38f * SfxGain;
                    if (Vol > 0.001f)
                    {
                        UGameplayStatics::PlaySoundAtLocation(this, CachedSlideHissSfx, GetActorLocation(), Vol, 1.06f);
                    }
                }
            }
        }
        else
        {
            const FVector TargetLoc = bDoorSlideTargetOpen ? (PrimaryClosedRelLoc + SlideOpenLocalOffset) : PrimaryClosedRelLoc;
            const FVector Cur = PrimaryMesh->GetRelativeLocation();
            if (!Cur.Equals(TargetLoc, 0.2f))
            {
                const FVector Next = FMath::VInterpTo(Cur, TargetLoc, DeltaSeconds, 4.2f);
                if (Next.Equals(TargetLoc, 0.2f))
                {
                    PrimaryMesh->SetRelativeLocation(TargetLoc);
                }
                else
                {
                    PrimaryMesh->SetRelativeLocation(Next);
                    bStillActive = true;
                }
            }
            else
            {
                PrimaryMesh->SetRelativeLocation(TargetLoc);
            }
        }
    }

    if (!bStillActive)
    {
        SetActorTickEnabled(false);
    }
}

FString AAftertoneInteractableActor::GetDynamicPrompt(const UAftertoneStorySubsystem* Story) const
{
    if (!Story) return DisplayName;

    // --- ACT 1: DOCK ---
    if (InteractId == TEXT("cell"))
    {
        return Story->HasFlag(TEXT("cell")) ? TEXT("查看空电芯插槽（父亲的字条）") : TEXT("拔出检修电芯（解锁气闸内门）");
    }
    if (InteractId == TEXT("buoy"))
    {
        return Story->HasFlag(TEXT("duplex")) ? TEXT("重听信标实况回线") : TEXT("操作 COM/02 信标回线校验台");
    }
    if (InteractId == TEXT("locker"))
    {
        return TEXT("查看旧物柜与检修工单");
    }
    if (InteractId == TEXT("door_dock_in"))
    {
        return Story->HasFlag(TEXT("cell")) ? FString() : TEXT("气闸内门（请先取出检修电芯）");
    }

    // --- ACT 1: COMMONS ---
    if (InteractId == TEXT("board"))
    {
        return TEXT("核查疏散名单、空钉孔与物资领用格");
    }
    if (InteractId == TEXT("window"))
    {
        if (Story->HasFlag(TEXT("duplex")) && Story->GetChannel().IsNone())
        {
            return TEXT("接通短波 · 追问窗外“潮汛号”的陆禾");
        }
        return !Story->GetChannel().IsNone() ? TEXT("收听“潮汛号”短波频道") : TEXT("接听窗边大厅短波台");
    }
    if (InteractId == TEXT("distributor"))
    {
        return Story->GetRoute().IsNone() ? TEXT("操作主配电台（插入最后一块电芯）") : TEXT("查看配电台供电与烧结状态");
    }
    if (InteractId == TEXT("door_clinic"))
    {
        return (Story->GetRoute() == TEXT("medical"))
            ? TEXT("进入低温诊疗室 C-07 · 唤醒岑遥（按 [E] 或走近进入）")
            : TEXT("检查气密内门 · 低温诊疗室 C-07（未通电）");
    }
    if (InteractId == TEXT("door_lift"))
    {
        return (Story->GetRoute() == TEXT("relay"))
            ? TEXT("进入货运升降井 PWR-06（按 [E] 或走近进入）")
            : TEXT("检查气密内门 · 货运升降井（未通电）");
    }

    // --- ACT 1: QUARTERS ---
    if (InteractId == TEXT("roster"))
    {
        return Story->HasFlag(TEXT("roster")) ? TEXT("重看六名儿童身高册") : TEXT("举起翻看床位合同背面的身高册");
    }
    if (InteractId == TEXT("tape"))
    {
        return Story->HasFlag(TEXT("tape")) ? TEXT("重听床头演习原带") : TEXT("回放床头演习原带");
    }
    if (InteractId == TEXT("kit"))
    {
        if (Story->HasFlag(TEXT("slingBag"))) return TEXT("查看空挂钩（气囊已取）");
        if (Story->HasFlag(TEXT("pattern"))) return TEXT("按苗圃白鲸线索打开工具柜底衬板（取折叠气囊）");
        if (Story->HasFlag(TEXT("record")) && Story->HasFlag(TEXT("chart"))) return TEXT("用岑遥留声签名打开工具柜（取折叠气囊）");
        return TEXT("检查宿舍工具柜（声纹锁闭锁）");
    }

    // --- CLINIC C-07 ---
    if (InteractId == TEXT("cen"))
    {
        if (Story->HasFlag(TEXT("boarded"))) return FString();
        if (!Story->HasFlag(TEXT("awakened"))) return TEXT("靠近呼唤，唤醒冷眠舱中的岑遥");
        if (Story->HasFlag(TEXT("well")) && !Story->HasFlag(TEXT("line"))) return TEXT("询问岑遥如何打捞井底的梁秋");
        if (Story->HasFlag(TEXT("rescuedLiang"))) return TEXT("与岑遥交谈（关于梁秋的鞋）");
        return Story->HasFlag(TEXT("cen")) ? TEXT("与岑遥继续交谈") : TEXT("与苏醒的岑遥交谈");
    }
    if (InteractId == TEXT("chart"))
    {
        if (Story->GetChannel() == TEXT("official") && !Story->HasFlag(TEXT("correctionCopy")))
        {
            return TEXT("揭开病历夹 · 取 00:17 蓝纸交接底联");
        }
        return Story->HasFlag(TEXT("chart")) ? TEXT("重看病历夹与 00:17 蓝纸底联") : TEXT("举起检视低温病历夹");
    }
    if (InteractId == TEXT("cabinet"))
    {
        if (Story->HasFlag(TEXT("well")) && !Story->HasFlag(TEXT("line")))
        {
            return TEXT("取出黄把手救生柜的双锁牵引绳（下放检修井救梁秋）");
        }
        return Story->HasFlag(TEXT("line")) ? TEXT("查看救生柜（双锁牵引绳已取走）") : TEXT("检查黄把手救生柜（双锁牵引绳）");
    }
    if (InteractId == TEXT("monitor"))
    {
        return TEXT("读取 C-07 低温遥测台");
    }
    if (InteractId == TEXT("door_commons"))
    {
        return TEXT("穿过气密内门 · 返回潮汐大厅");
    }
    if (InteractId == TEXT("door_pumps"))
    {
        return Story->HasFlag(TEXT("cen"))
            ? TEXT("穿过气密内门 · 进入潮汐泵房")
            : TEXT("检查气密内门 · 潮汐泵房（闭锁）");
    }

    // --- M3: PUMPS (潮汐泵房) ---
    if (InteractId == TEXT("door_clinic_return"))
    {
        return TEXT("穿过气密内门 · 返回低温诊疗室 C-07");
    }
    if (InteractId == TEXT("valve_0") || InteractId == TEXT("valve_1") || InteractId == TEXT("valve_2") || InteractId == TEXT("valve_3"))
    {
        const int32 Idx = FCString::Atoi(*InteractId.ToString().Right(1));
        if (Story->IsPumpValveFixed(Idx)) return FString::Printf(TEXT("手轮阀 V-0%d（已拧紧封死）"), Idx + 1);
        return FString::Printf(TEXT("手轮阀 V-0%d · 长按 [E] 分段拧紧（建议先切 [Q] 听诊辨别真假漏汽）"), Idx + 1);
    }
    if (InteractId == TEXT("vent_entry"))
    {
        return Story->HasFlag(TEXT("nursery"))
            ? TEXT("拉下应急梯口盖板 · 钻入上层 3D 维修通风管绕进第七苗圃")
            : TEXT("上层维修通风管盖板（仅泵房主门失压封锁时启用）");
    }
    if (InteractId == TEXT("vent_exit"))
    {
        return TEXT("推开末端检修天窗 · 落入第七苗圃前厅");
    }
    if (InteractId == TEXT("relay_lamp"))
    {
        if (!Story->HasFlag(TEXT("ferry"))) return TEXT("270° 舷窗黄铜信号灯（未分配给潮汛号引航）");
        return Story->HasFlag(TEXT("morse_ok"))
            ? TEXT("270° 舷窗黄铜信号灯（潮汛号已闪白灯确认应答）")
            : TEXT("握住 270° 舷窗黄铜信号灯 · 纯 3D 实景打摩斯 R 码（· — ·）");
    }
    if (InteractId == TEXT("hydraulics"))
    {
        if (Story->HasFlag(TEXT("pressure"))) return TEXT("查看 HYD/04 玻意耳均压台（双缸已齐平 4.0 MPa）");
        return Story->AreAllPumpLeaksFixed()
            ? TEXT("操作 HYD/04 玻意耳双缸均压台（20L / 60L 配平）")
            : TEXT("HYD/04 均压台（管网喷汽失压中，先关死泵房 2 只漏气红轮阀）");
    }
    if (InteractId == TEXT("diverter"))
    {
        if (!Story->HasFlag(TEXT("pressure"))) return TEXT("检查分流阀（储气均压联锁闭锁）");
        if (Story->HasFlag(TEXT("well")) || Story->HasFlag(TEXT("nursery"))) return TEXT("查看分流阀状态（铅封已落下）");
        return TEXT("操作储气分流阀（选择保住检修井或第七苗圃）");
    }
    if (InteractId == TEXT("gauge"))
    {
        if (Story->GetChannel() == TEXT("quiet") && !Story->HasFlag(TEXT("deliveryCode")))
        {
            return TEXT("贴近回压管 · 接听井上层老严敲出的收货灯号");
        }
        return TEXT("贴近左右回压拾音管（倾听井底与苗圃）");
    }
    if (InteractId == TEXT("winch"))
    {
        if (!Story->HasFlag(TEXT("well"))) return TEXT("查看检修井口与绞盘（井底未保压）");
        if (Story->HasFlag(TEXT("rescuedLiang"))) return TEXT("查看井口安全带与绞盘");
        return Story->HasFlag(TEXT("line"))
            ? TEXT("挂上双锁牵引绳 · 长按 [E / 空格] 张力控载提拉梁秋出井")
            : TEXT("检查井口绞盘（需回诊疗室救生柜取双锁牵引绳）");
    }
    if (InteractId == TEXT("liang_pumps"))
    {
        return (Story->HasFlag(TEXT("rescuedLiang")) && !Story->HasFlag(TEXT("boarded")))
            ? TEXT("与刚出井的保育员梁秋交谈") : FString();
    }
    if (InteractId == TEXT("door_garden"))
    {
        if (Story->HasFlag(TEXT("nursery")))
        {
            return TEXT("主气密门已因泵房失压防爆锁死！请跑向东北角黄色梯口钻入上层通风管");
        }
        return Story->HasFlag(TEXT("rescuedLiang")) ? FString() : TEXT("气密内门 · 第七苗圃（先完成泵房保压或接出梁秋）");
    }

    // --- M3: GARDEN (第七苗圃) ---
    if (InteractId == TEXT("knock"))
    {
        if (Story->HasFlag(TEXT("nursery")))
        {
            return Story->HasFlag(TEXT("resonance"))
                ? TEXT("查看 ECLSS-07 苗圃混气生保台（呼吸窗稳定）")
                : TEXT("操作 ECLSS-07 航天混气生保台（配齐 O2/N2/CO2 并手敲三短一长）");
        }
        return Story->HasFlag(TEXT("resonance"))
            ? TEXT("重看 ACU/12 声纹耦合器（门后已通）")
            : TEXT("操作 ACU/12 声纹耦合器（调频并回敲三短一长）");
    }
    if (InteractId == TEXT("nursery_gate"))
    {
        if (Story->HasFlag(TEXT("resonance"))) return FString();
        return Story->HasFlag(TEXT("nursery"))
            ? TEXT("苗圃内门（先在 ECLSS-07 调出安全呼吸混气并手敲暗号）")
            : TEXT("苗圃内门（门闩从里面反锁，先用声纹耦合器回敲）");
    }
    if (InteractId == TEXT("postcard"))
    {
        return TEXT("查看墙上的蜡笔白鲸壁画与三年身高刻度");
    }
    if (InteractId == TEXT("bunks"))
    {
        if (!Story->HasFlag(TEXT("resonance"))) return FString();
        if (Story->HasFlag(TEXT("boarded"))) return TEXT("查看已经撤空的六个避难铺位");
        if (Story->HasFlag(TEXT("nursery"))) return TEXT("走向小穗与孩子们 · 报数并安排全员撤离");
        if (Story->HasFlag(TEXT("slingBag"))) return TEXT("铺开折叠气囊 · 接回内圈三名孩子与全员撤离");
        return TEXT("与梁秋和孩子们核对铺位 · 决定撤离方案");
    }
    if (InteractId == TEXT("xiaosui_garden"))
    {
        return (Story->HasFlag(TEXT("resonance")) && !Story->HasFlag(TEXT("boarded")))
            ? TEXT("与领头女孩小穗交谈") : FString();
    }
    if (InteractId == TEXT("liang_garden"))
    {
        return (Story->HasFlag(TEXT("rescuedLiang")) && Story->HasFlag(TEXT("resonance")) && !Story->HasFlag(TEXT("boarded")))
            ? TEXT("与白鲸壁画旁的梁秋交谈") : FString();
    }
    if (InteractId == TEXT("door_cradle"))
    {
        if (Story->GetRoute() == TEXT("relay"))
        {
            return TEXT("穿过气密内门 · 返回外环天线观景廊");
        }
        return Story->HasFlag(TEXT("boarded")) ? FString() : TEXT("气密内门 · 逃生艇坞（先在苗圃完成人员清点撤离）");
    }

    // --- M4: RELAY BRANCH (货运升降井 / 声纹档案库 / 外环天线) ---
    if (InteractId == TEXT("door_commons_return"))
    {
        return TEXT("穿过气密内门 · 返回潮汐大厅");
    }
    if (InteractId == TEXT("bus"))
    {
        if (Story->HasFlag(TEXT("circuit")))
        {
            return TEXT("查看 PWR/06 升降机配电柜（48V 直流母线已稳定合闸）");
        }
        if (Story->IsCircuitBreakerArmed())
        {
            return TEXT("48V 实体主断路器已就绪 · 长按 [E / 空格] 1.5s 拉合起升封存货台");
        }
        return TEXT("操作 PWR/06 货运升降机 48V 直流配电柜（可先用 [Q] 沿北墙听漏电嗡鸣）");
    }
    if (InteractId == TEXT("manifest"))
    {
        if (Story->GetChannel() == TEXT("official") && !Story->HasFlag(TEXT("correctionCopy")))
        {
            return TEXT("举起货运载重票夹 · 揭开 00:17 蓝纸交接底联");
        }
        return Story->HasFlag(TEXT("manifest")) ? TEXT("重看货运载重票与 00:17 蓝纸底联") : TEXT("举起检视货运载重票夹");
    }
    if (InteractId == TEXT("seal"))
    {
        if (!Story->HasFlag(TEXT("circuit"))) return TEXT("观察深井下方（先复电升起封存货台）");
        return Story->HasFlag(TEXT("seal"))
            ? TEXT("重看机械铜盘齿痕（站时 00:17）")
            : TEXT("读取并拓取机械铜盘 00:17 独立签章");
    }
    if (InteractId == TEXT("door_archive"))
    {
        return Story->HasFlag(TEXT("circuit")) ? FString() : TEXT("气密内门 · 声纹档案库（先修复升降机配电柜升起货台）");
    }
    if (InteractId == TEXT("reader"))
    {
        return (Story->HasFlag(TEXT("broadcast")) || Story->HasFlag(TEXT("ferry")))
            ? TEXT("查看外环出站信道分配状态")
            : TEXT("操作 ARC-03 档案终端 · 选择唯一一次出站信道");
    }
    if (InteractId == TEXT("spool"))
    {
        if (Story->HasFlag(TEXT("broadcast")) && Story->HasFlag(TEXT("seal")) && !Story->HasFlag(TEXT("signed")))
        {
            return TEXT("操作 MAG/09 16 秒实机走带与听觉消磁台");
        }
        return Story->HasFlag(TEXT("signed")) ? TEXT("重听已合验的事故母盘（第十七分钟）") : TEXT("转动磁带盘 · 收听事故母盘（第十七分钟）");
    }
    if (InteractId == TEXT("reel"))
    {
        if (Story->HasFlag(TEXT("ferry")) && !Story->HasFlag(TEXT("transponder")))
        {
            return TEXT("在引航卷带录制“认船的歌” · 生成潮汛号进场应答");
        }
        if (Story->GetChannel() == TEXT("quiet") && !Story->HasFlag(TEXT("deliveryCode")))
        {
            return TEXT("翻看引航卷带底部的旧饭票 · 查找潮汛号收货灯号");
        }
        return TEXT("检视货运引航卷带（登船握手音）");
    }
    if (InteractId == TEXT("door_antenna"))
    {
        const bool bOpen = Story->HasFlag(TEXT("signed")) || Story->HasFlag(TEXT("transponder"));
        return bOpen ? FString() : TEXT("气密内门 · 外环天线观景廊（先在档案库合验母盘或制作进场应答）");
    }
    if (InteractId == TEXT("bearing"))
    {
        if (Story->HasFlag(TEXT("ferry")))
        {
            if (!Story->HasFlag(TEXT("morse_ok")))
            {
                return TEXT("CX-NAV 开普勒轨道导引台（先操作窗边黄铜信号灯与潮汛号摩斯应答）");
            }
            return Story->HasFlag(TEXT("signal"))
                ? TEXT("查看 CX-NAV 潮汛号开普勒轨道导引仪（靠泊轨道已同步）")
                : TEXT("操作 CX-NAV 潮汛号开普勒轨道导引仪（逆轨降高追近 · 顺轨抬升锁速）");
        }
        return Story->HasFlag(TEXT("signal"))
            ? TEXT("查看 RF/17 双站测向仪（真实载波 K07 已锁定）")
            : TEXT("操作 RF/17 外环双站测向仪（同步偏转窗外天线寻真载波）");
    }
    if (InteractId == TEXT("dish"))
    {
        if (!Story->HasFlag(TEXT("broadcast"))) return TEXT("查看高增益下行发报碟（未分配给取证信道）");
        if (Story->HasFlag(TEXT("sent"))) return TEXT("查看下行发报回执（十二座港口已确认接收）");
        return Story->HasFlag(TEXT("signal"))
            ? TEXT("操作高增益下行发报碟 · 决定公开或脱敏发送母盘")
            : TEXT("检查下行发报碟（须先完成 RF/17 双站测向）");
    }
    if (InteractId == TEXT("beacon"))
    {
        if (!Story->HasFlag(TEXT("ferry"))) return TEXT("查看货运引航信标（未分配给潮汛号）");
        if (Story->HasFlag(TEXT("sent"))) return TEXT("收听潮汛号引航确认回电");
        return Story->HasFlag(TEXT("signal"))
            ? TEXT("操作引航信标 · 为窗外潮汛号指定靠泊舷口")
            : TEXT("检查引航信标（须先在 CX-NAV 导引仪完成轨道矢量对准）");
    }
    if (InteractId == TEXT("door_cradle_relay"))
    {
        return Story->HasFlag(TEXT("sent"))
            ? TEXT("穿过气密内门 · 前往逃生艇坞执行离港")
            : TEXT("气密内门 · 逃生艇坞（先完成外环天线发报或引航）");
    }

    // --- M3: CRADLE (逃生艇坞) ---
    if (InteractId == TEXT("seats"))
    {
        if (Story->GetChannel() == TEXT("official") && Story->HasFlag(TEXT("correctionCopy")) && !Story->HasFlag(TEXT("countersigned")))
        {
            return TEXT("核对乘员单并签下“阿澄” · 联签港务复搜更正单");
        }
        return TEXT("检查逃生艇乘员舱与核对单");
    }
    if (InteractId == TEXT("porthole"))
    {
        return TEXT("透过艇坞舷窗观察望潮号与地球海面");
    }
    if (InteractId == TEXT("lamp"))
    {
        if (Story->GetChannel() != TEXT("quiet")) return TEXT("检查舷侧黄铜信号灯（未接通潮汛号私线）");
        if (Story->HasFlag(TEXT("lampReply"))) return TEXT("查看舷侧信号灯（潮汛号已回闪两短）");
        return Story->HasFlag(TEXT("deliveryCode"))
            ? TEXT("握住 SIG/10 舷侧黄铜信号灯 · 纯 3D 实景打出收货灯号（· — ·）")
            : ((Story->GetRoute() == TEXT("medical") && Story->HasFlag(TEXT("nursery")))
                ? TEXT("检查舷侧信号灯（泵房主门已焊死无法回取收货灯号）")
                : ((Story->GetRoute() == TEXT("relay"))
                    ? TEXT("检查舷侧信号灯（尚缺收货灯号，翻看声纹档案库引航卷带盒底旧饭票）")
                    : TEXT("检查舷侧信号灯（尚缺收货灯号，听泵房回压管）")));
    }
    if (InteractId == TEXT("launch"))
    {
        return TEXT("操作 POD-04 离港终端 · 执行最后清点与离港程序");
    }
    return DisplayName;
}

void AAftertoneInteractableActor::RefreshVisualState(const UAftertoneStorySubsystem* Story, bool bPlayUnlockSfx, bool bSnapInstant)
{
    if (!ShowOnlyWhenFlagSet.IsNone() && Story)
    {
        const bool bShow = Story->HasFlag(ShowOnlyWhenFlagSet);
        if (PrimaryMesh)
        {
            PrimaryMesh->SetVisibility(bShow);
            PrimaryMesh->SetCollisionEnabled(bShow ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
        }
        if (FocusVolume)
        {
            FocusVolume->SetCollisionEnabled(bShow ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
        }
    }

    if (!HidePrimaryWhenFlagSet.IsNone() && PrimaryMesh && Story)
    {
        const bool bHidden = Story->HasFlag(HidePrimaryWhenFlagSet);
        PrimaryMesh->SetVisibility(!bHidden);
        PrimaryMesh->SetCollisionEnabled(bHidden ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
        if (FocusVolume)
        {
            FocusVolume->SetCollisionEnabled(bHidden ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
        }
    }

    if (!bIsDoor)
    {
        return;
    }

    bool bUnlocked = true;
    if (!UnlockRequiredFlag.IsNone())
    {
        const bool bMainOk = (Story && Story->HasFlag(UnlockRequiredFlag));
        const bool bAltOk = (!UnlockRequiredFlagAlt.IsNone() && Story && Story->HasFlag(UnlockRequiredFlagAlt));
        bUnlocked = bUnlocked && (bMainOk || bAltOk);
    }
    // V2.0 A2 Nursery divergence: main Pumps->Garden bulkhead door EMERGENCY BLAST-LOCKS SHUT so player must climb Upper Vent Tunnel!
    if (InteractId == TEXT("door_garden") && Story && Story->HasFlag(TEXT("nursery")))
    {
        bUnlocked = false;
    }
    if (!UnlockRequiredRoute.IsNone())
    {
        bUnlocked = bUnlocked && (Story && Story->GetRoute() == UnlockRequiredRoute);
    }

    const bool bRelayCradleReturn = (InteractId == TEXT("door_cradle") && Story && Story->GetRoute() == TEXT("relay"));
    if (bRelayCradleReturn)
    {
        bUnlocked = true;
    }

    const FLinearColor Color = bUnlocked
        ? FLinearColor(0.14f, 0.88f, 0.62f, 1.f)
        : FLinearColor(0.95f, 0.30f, 0.12f, 1.f);

    BaseStatusLightIntensity = bUnlocked ? 260.f : 175.f;
    const bool bJustUnlockedLive = (!bSnapInstant && bPlayUnlockSfx && bUnlocked && !bWasUnlocked);

    if (StatusLight)
    {
        StatusLight->SetLightColor(Color);
        StatusLight->SetIntensity(BaseStatusLightIntensity);
    }
    if (DynamicLedMat)
    {
        DynamicLedMat->SetVectorParameterValue(TEXT("LedColor"), Color);
    }

    bool bNeedTick = false;
    if (bSnapInstant)
    {
        DoorUnlockDelaySec = 0.f;
        StatusLightPulseTimer = 0.f;
        bPlayedSlideHiss = true;
    }

    if (bSlideOpenWhenUnlocked)
    {
        // Separate "interactable/unlocked" from "physically slid open": Relay's door_cradle stays closed & solid as a return portal!
        const bool bPhysicalOpen = bUnlocked && !bRelayCradleReturn;
        const bool bTargetChanged = (bPhysicalOpen != bDoorSlideTargetOpen);
        bDoorSlideTargetOpen = bPhysicalOpen;
        const FVector TargetLoc = bPhysicalOpen ? (PrimaryClosedRelLoc + SlideOpenLocalOffset) : PrimaryClosedRelLoc;
        if (PrimaryMesh)
        {
            PrimaryMesh->SetCollisionEnabled(bPhysicalOpen ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
            if (bSnapInstant)
            {
                PrimaryMesh->SetRelativeLocation(TargetLoc);
            }
            else if (!PrimaryMesh->GetRelativeLocation().Equals(TargetLoc, 0.2f))
            {
                if (bJustUnlockedLive && bPhysicalOpen)
                {
                    // Stage 1 mechanical bolt-release beat before armored door slides open!
                    DoorUnlockDelaySec = 0.22f;
                    bPlayedSlideHiss = false;
                }
                else if (bTargetChanged || !bPhysicalOpen)
                {
                    DoorUnlockDelaySec = 0.f;
                }
                bNeedTick = true;
            }
            else if (!bPhysicalOpen)
            {
                DoorUnlockDelaySec = 0.f;
            }
        }
        if (FocusVolume)
        {
            FocusVolume->SetCollisionEnabled(bPhysicalOpen ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
        }
    }

    if (bJustUnlockedLive)
    {
        StatusLightPulseTimer = 0.85f;
        bNeedTick = true;
        if (!CachedUnlockSfx)
        {
            CachedUnlockSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/SFX/sfx_door_unlock"));
        }
        AAftertoneClinicCharacter* PlayerChar = nullptr;
        if (APawn* PlayerPawn = UGameplayStatics::GetPlayerPawn(this, 0))
        {
            PlayerChar = Cast<AAftertoneClinicCharacter>(PlayerPawn);
        }
        if (CachedUnlockSfx)
        {
            const float Vol = 0.88f * (PlayerChar ? PlayerChar->GetEffectiveSfxGain() : 1.0f);
            if (Vol > 0.001f)
            {
                UGameplayStatics::PlaySoundAtLocation(this, CachedUnlockSfx, GetActorLocation(), Vol);
            }
        }
        if (PlayerChar)
        {
            const float Dist = FVector::Dist(PlayerChar->GetActorLocation(), GetActorLocation());
            if (Dist <= 1400.f)
            {
                const float Scale = FMath::Lerp(0.18f, 0.08f, FMath::Clamp(Dist / 1400.f, 0.f, 1.f));
                PlayerChar->AddCameraShake(Scale);
            }
        }
    }

    if (StatusLightPulseTimer > 0.f || DoorUnlockDelaySec > 0.f)
    {
        bNeedTick = true;
    }

    SetActorTickEnabled(bNeedTick);
    bWasUnlocked = bUnlocked;
}
