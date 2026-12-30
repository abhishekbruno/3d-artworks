#include "FloralEyeGameMode.h"
#include "FloralEyeOrbitPawn.h"

AFloralEyeGameMode::AFloralEyeGameMode()
{
	DefaultPawnClass = AFloralEyeOrbitPawn::StaticClass();
}
