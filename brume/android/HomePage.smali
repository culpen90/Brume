.class public final Lio/github/culpen90/brume/HomePage;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.implements Ljava/util/function/Consumer;

.field private final fragment:Landroidx/fragment/app/Fragment;

.method private constructor <init>(Landroidx/fragment/app/Fragment;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lio/github/culpen90/brume/HomePage;->fragment:Landroidx/fragment/app/Fragment;
    return-void
.end method

.method public static compose(Landroidx/compose/foundation/layout/PaddingValues;Landroidx/fragment/app/Fragment;Landroidx/compose/runtime/Composer;)V
    .locals 6
    new-instance v0, Lio/github/culpen90/brume/HomePage;
    invoke-direct {v0, p1}, Lio/github/culpen90/brume/HomePage;-><init>(Landroidx/fragment/app/Fragment;)V
    sget-object v1, Landroidx/compose/foundation/layout/SizeKt;->FillWholeMaxSize:Landroidx/compose/foundation/layout/FillElement;
    invoke-static {v1, p0}, Landroidx/compose/foundation/layout/PaddingKt;->padding(Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/layout/PaddingValues;)Landroidx/compose/ui/Modifier;
    move-result-object v1
    const/4 v2, 0x0
    move-object v3, p2
    const/4 v4, 0x0
    const/4 v5, 0x4
    invoke-static/range {v0 .. v5}, Landroidx/compose/ui/viewinterop/AndroidView_androidKt;->AndroidView(Lkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/Composer;II)V
    return-void
.end method

.method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 1
    check-cast p1, Landroid/content/Context;
    new-instance v0, Lio/github/culpen90/brume/StartPage;
    invoke-direct {v0, p1, p0}, Lio/github/culpen90/brume/StartPage;-><init>(Landroid/content/Context;Ljava/util/function/Consumer;)V
    return-object v0
.end method

.method public final accept(Ljava/lang/Object;)V
    .locals 8
    iget-object v0, p0, Lio/github/culpen90/brume/HomePage;->fragment:Landroidx/fragment/app/Fragment;
    invoke-static {v0}, Lkotlin/jdk7/AutoCloseableKt;->findNavController(Landroidx/fragment/app/Fragment;)Landroidx/navigation/NavController;
    move-result-object v1
    invoke-static {v1}, Lorg/mozilla/fenix/ext/NavControllerKt;->openToBrowser(Landroidx/navigation/NavController;)V
    invoke-virtual {v0}, Landroidx/fragment/app/Fragment;->requireContext()Landroid/content/Context;
    move-result-object v0
    invoke-static {v0}, Lorg/mozilla/fenix/ext/ContextKt;->getComponents(Landroid/content/Context;)Lorg/mozilla/fenix/components/Components;
    move-result-object v0
    invoke-virtual {v0}, Lorg/mozilla/fenix/components/Components;->getUseCases()Lorg/mozilla/fenix/components/UseCases;
    move-result-object v0
    invoke-virtual {v0}, Lorg/mozilla/fenix/components/UseCases;->getFenixBrowserUseCases()Lorg/mozilla/fenix/components/usecases/FenixBrowserUseCases;
    move-result-object v0
    move-object v1, p1
    check-cast v1, Ljava/lang/String;
    const/4 v2, 0x1
    const/4 v3, 0x0
    const/4 v4, 0x0
    const/4 v5, 0x0
    const/4 v6, 0x0
    const/16 v7, 0xfc
    invoke-static/range {v0 .. v7}, Lorg/mozilla/fenix/components/usecases/FenixBrowserUseCases;->loadUrlOrSearch$default(Lorg/mozilla/fenix/components/usecases/FenixBrowserUseCases;Ljava/lang/String;ZZZLmozilla/components/browser/state/search/SearchEngine;Lmozilla/components/concept/engine/EngineSession$LoadUrlFlags;I)V
    return-void
.end method
