# Imagen unica parametrizada para cualquier microservicio .NET del monorepo.
#   docker build --build-arg PROJECT=<ruta .csproj> --build-arg ASSEMBLY=<AssemblyName> .
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG PROJECT
WORKDIR /src
COPY Directory.Build.props ./
COPY WorkSpaceManager_FullStack/src/ WorkSpaceManager_FullStack/src/
RUN dotnet publish "$PROJECT" -c Release -o /app /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:8.0
ARG ASSEMBLY
ENV ASSEMBLY=${ASSEMBLY} \
    ASPNETCORE_HTTP_PORTS=8080
WORKDIR /app
COPY --from=build /app .
USER app
EXPOSE 8080
ENTRYPOINT ["sh", "-c", "exec dotnet \"$ASSEMBLY.dll\""]
