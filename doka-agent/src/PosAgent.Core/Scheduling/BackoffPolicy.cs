namespace PosAgent.Core.Scheduling;

/// <summary>Экспоненциальный backoff с джиттером: 30с → 1м → 2м → 5м → 10м → 15м.</summary>
public static class BackoffPolicy
{
    private static readonly TimeSpan[] Steps =
    [
        TimeSpan.FromSeconds(30),
        TimeSpan.FromMinutes(1),
        TimeSpan.FromMinutes(2),
        TimeSpan.FromMinutes(5),
        TimeSpan.FromMinutes(10),
        TimeSpan.FromMinutes(15),
    ];

    public static TimeSpan MaxDelay => Steps[^1];

    public static TimeSpan GetDelay(int attempts, TimeSpan? retryAfter = null)
    {
        if (retryAfter is { } requested)
        {
            if (requested <= TimeSpan.Zero)
            {
                return TimeSpan.Zero;
            }

            return requested > MaxDelay ? MaxDelay : requested;
        }

        var index = Math.Clamp(attempts, 0, Steps.Length - 1);
        var baseDelay = Steps[index];

        // Джиттер ±20%, чтобы кассы не били в сервер одновременно.
        var factor = 0.8 + (Random.Shared.NextDouble() * 0.4);
        var delay = TimeSpan.FromMilliseconds(baseDelay.TotalMilliseconds * factor);
        return delay > MaxDelay ? MaxDelay : delay;
    }
}
