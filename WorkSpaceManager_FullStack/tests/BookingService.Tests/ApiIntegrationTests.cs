using System.Net;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using WorkSpaceManager.BookingService.Data;
using Xunit;

namespace WorkSpaceManager.BookingService.Tests;

// Pruebas de integracion: levantan el servicio completo en memoria (pipeline HTTP,
// autenticacion, health checks) sustituyendo SQL Server por una BD en memoria.
public class ApiIntegrationTests : IClassFixture<ApiIntegrationTests.Factory>
{
    public class Factory : WebApplicationFactory<Program>
    {
        protected override void ConfigureWebHost(Microsoft.AspNetCore.Hosting.IWebHostBuilder builder)
        {
            builder.ConfigureServices(services =>
            {
                var sqlServer = services.Single(d => d.ServiceType == typeof(DbContextOptions<BookingDbContext>));
                services.Remove(sqlServer);
                services.AddDbContext<BookingDbContext>(o => o.UseInMemoryDatabase("integration"));
            });
        }
    }

    private readonly HttpClient _client;

    public ApiIntegrationTests(Factory factory) => _client = factory.CreateClient();

    [Fact]
    public async Task Health_responde_healthy()
    {
        var response = await _client.GetAsync("/health");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal("Healthy", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Liveness_responde_sin_depender_de_la_bd()
    {
        var response = await _client.GetAsync("/health/live");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task Api_de_reservas_exige_autenticacion()
    {
        var response = await _client.GetAsync("/api/bookings/my-bookings");
        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }
}
