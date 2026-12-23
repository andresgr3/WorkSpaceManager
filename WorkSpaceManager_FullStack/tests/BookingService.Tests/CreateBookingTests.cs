using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.DTOs;
using WorkSpaceManager.Shared.Models;
using Xunit;
using BookingSvc = WorkSpaceManager.BookingService.Services.BookingService;

namespace WorkSpaceManager.BookingService.Tests;

// Pruebas unitarias de la logica de negocio de reservas (BD en memoria, sin SQL Server).
public class CreateBookingTests
{
    private static readonly Guid Tenant = Guid.NewGuid();
    private static readonly Guid User = Guid.NewGuid();

    private static (BookingSvc svc, BookingDbContext db, Desk desk) Build()
    {
        var options = new DbContextOptionsBuilder<BookingDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;
        var db = new BookingDbContext(options);
        var desk = new Desk { TenantId = Tenant, FloorId = Guid.NewGuid(), DeskNumber = "D-01", IsAvailable = true };
        db.Desks.Add(desk);
        db.SaveChanges();
        return (new BookingSvc(db, NullLogger<BookingSvc>.Instance), db, desk);
    }

    private static CreateBookingRequest Request(Guid? deskId, int fromHour, int toHour) => new()
    {
        DeskId = deskId,
        BookingDate = new DateTime(2030, 1, 15),
        StartTime = TimeSpan.FromHours(fromHour),
        EndTime = TimeSpan.FromHours(toHour)
    };

    [Fact]
    public async Task Rechaza_reserva_sin_puesto_ni_sala()
    {
        var (svc, _, _) = Build();
        var result = await svc.CreateBookingAsync(User, Tenant, Request(null, 9, 10));
        Assert.False(result.Success);
    }

    [Fact]
    public async Task Rechaza_hora_fin_anterior_o_igual_a_inicio()
    {
        var (svc, _, desk) = Build();
        var result = await svc.CreateBookingAsync(User, Tenant, Request(desk.Id, 10, 10));
        Assert.False(result.Success);
        Assert.Equal("End time must be after start time", result.Message);
    }

    [Fact]
    public async Task Rechaza_puesto_de_otro_tenant()
    {
        var (svc, _, desk) = Build();
        var result = await svc.CreateBookingAsync(User, Guid.NewGuid(), Request(desk.Id, 9, 10));
        Assert.Equal("Desk not found", result.Message);
    }

    [Fact]
    public async Task Crea_reserva_confirmada_y_la_persiste()
    {
        var (svc, db, desk) = Build();
        var result = await svc.CreateBookingAsync(User, Tenant, Request(desk.Id, 9, 11));
        Assert.True(result.Success);
        Assert.Equal(BookingStatus.Confirmed, result.Data!.Status);
        Assert.Equal(1, await db.Bookings.CountAsync());
    }

    [Fact]
    public async Task Detecta_solapamiento_en_el_mismo_puesto()
    {
        var (svc, _, desk) = Build();
        await svc.CreateBookingAsync(User, Tenant, Request(desk.Id, 9, 11));
        var overlapping = await svc.CreateBookingAsync(Guid.NewGuid(), Tenant, Request(desk.Id, 10, 12));
        var adjacent = await svc.CreateBookingAsync(Guid.NewGuid(), Tenant, Request(desk.Id, 11, 12));
        Assert.False(overlapping.Success);
        Assert.True(adjacent.Success);
    }
}
