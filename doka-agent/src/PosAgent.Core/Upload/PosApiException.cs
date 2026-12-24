namespace PosAgent.Core.Upload;

public class PosApiException : Exception
{
    public PosApiException(string message, int? statusCode = null, Exception? inner = null)
        : base(message, inner)
    {
        StatusCode = statusCode;
    }

    public int? StatusCode { get; }
}

/// <summary>401/403 — ключ неверный или отозван. Отправку нужно остановить.</summary>
public sealed class PosApiAuthException : PosApiException
{
    public PosApiAuthException(string message, int? statusCode = null, Exception? inner = null)
        : base(message, statusCode, inner)
    {
    }
}

/// <summary>404 — источник не зарегистрирован на сервере.</summary>
public sealed class PosApiNotFoundException : PosApiException
{
    public PosApiNotFoundException(string message, int? statusCode = null, Exception? inner = null)
        : base(message, statusCode, inner)
    {
    }
}

/// <summary>400/422 — сервер отверг данные. Повторять бессмысленно.</summary>
public sealed class PosApiRejectedException : PosApiException
{
    public PosApiRejectedException(string message, int? statusCode = null, Exception? inner = null)
        : base(message, statusCode, inner)
    {
    }
}

/// <summary>409 — сервер считает пакет уже принятым (идемпотентность).</summary>
public sealed class PosApiConflictException : PosApiException
{
    public PosApiConflictException(string message, int? statusCode = null) : base(message, statusCode)
    {
    }
}

/// <summary>5xx, таймаут, сеть, 429 — временная ошибка, нужен повтор.</summary>
public sealed class PosApiTransientException : PosApiException
{
    public PosApiTransientException(string message, TimeSpan? retryAfter = null, Exception? inner = null)
        : base(message, null, inner)
    {
        RetryAfter = retryAfter;
    }

    public TimeSpan? RetryAfter { get; }
}
