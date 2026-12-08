
create database FarmFlow;
use FarmFlow;

--Users table
create table Users(
UserID char(3) primary key,
Username varchar(50) not null,
Password varchar(50) not null,
Role varchar(50) not null
);

insert into Users values
('001', 'admin1', 'a1', 'Admin'),
('002', 'admin2', 'a2', 'Admin'),
('003', 'manager1', 'm1', 'Manager'),
('004', 'manager2', 'm2', 'Manager'),
('005', 'generaluser1', 'gu1', 'General User'),
('006', 'generaluser2', 'gu2', 'General User');


--Plots table
create table Plots(
PlotID char(4) primary key,
PlotName char(2) not null,
Status varchar(30) not null
);

insert into Plots values
('P001', 'A1', 'In use'),
('P002', 'A2', 'In use'),
('P003', 'A3', 'In use'),
('P004', 'B1', 'Under maintenance'),
('P005', 'B2', 'In use'),
('P006', 'B3', 'In use'),
('P007', 'C1', 'In use'),
('P008', 'C2', 'Available'),
('P009', 'C3', 'Available');


--Products table
create table Products(
ProductID char(7) primary key,
ProductName varchar(50) not null,
ProductCategory varchar(30) not null
);

insert into Products values
('PROD001', 'Wheat', 'Crop'),
('PROD002', 'Rice', 'Crop'),
('PROD003', 'Cotton', 'Crop'),
('PROD004', 'Sugarcane', 'Crop'),
('PROD005', 'Potato', 'Crop'),
('PROD006', 'Tomato', 'Crop'),
('PROD007', 'Onion', 'Crop'),
('PROD008', 'Mango', 'Crop'),
('PROD009', 'Banana', 'Crop'),
('PROD010', 'Corn', 'Crop'),
('PROD011', 'Strawberry', 'Crop'),
('PROD012', 'Coffee beans', 'Crop'),
('PROD013', 'Cow Milk', 'Animal Product'),
('PROD014', 'Wool', 'Animal Product'),
('PROD015', 'Goat Milk', 'Animal Product'),
('PROD016', 'Egg', 'Animal Product'),
('PROD017', 'Wheat Flour', 'Manufactured Product'),
('PROD018', 'Rice Flour', 'Manufactured Product'),
('PROD019', 'Cotton Yarn', 'Manufactured Product'),
('PROD020', 'Bread', 'Manufactured Product'),
('PROD021', 'Cheese', 'Manufactured Product'),
('PROD022', 'Butter', 'Manufactured Product'),
('PROD023', 'Strawberry Jam', 'Manufactured Product'),
('PROD024', 'Tomato Sauce', 'Manufactured Product'),
('PROD025', 'Coffee Powder', 'Manufactured Product'),
('PROD026', 'Corn Flour', 'Manufactured Product'),
('PROD027', 'Potato Flour', 'Manufactured Product'),
('PROD028', 'Yoghurt', 'Manufactured Product'),
('PROD029', 'Wool Yarn', 'Manufactured Product'),
('PROD030', 'Strawberry Cake', 'Manufactured Product');


--Crops table
create table Crops(
CropID char(7) primary key,
CropType varchar(40) not null,
GrowthDuration varchar(60) not null,
foreign key (CropID) references Products(ProductID)
);

insert into Crops values
('PROD001', 'Cereal', '120 days'),
('PROD002', 'Cereal', '150 days'),
('PROD003', 'Cash Crop', '180 days'),
('PROD004', 'Cash Crop', '365 days'),
('PROD005', 'Vegetable', '100 days'),
('PROD006', 'Vegetable', '90 days'),
('PROD007', 'Vegetable', '120 days'),
('PROD008', 'Fruit', '150 days'),
('PROD009', 'Fruit', '300 days'),
('PROD010', 'Cereal', '100 days'),
('PROD011', 'Fruit', '90 days'),
('PROD012', 'Cash Crop', '180 days');


--Workstations table
create table Workstations(
WorkstationID char(4) primary key,
WorkstationName varchar(50) not null,
AssignedTo char(3) not null,
foreign key (AssignedTo) references Users(UserID)
);

insert into Workstations values
('W001', 'Bakery Station', '003'),
('W002', 'Dairy Processing Station', '004'),
('W003', 'Textile Station', '004'),
('W004', 'Food Processing Station', '003'),
('W005', 'Wind Mill', '004');


--Livestock table
create table Livestock(
LivestockID char(4) primary key,
LivestockName varchar(30) not null,
LivestockQuantity int not null
);

insert into Livestock values
('L001', 'Cow', 10),
('L002', 'Sheep', 15),
('L003', 'Goat', 25),
('L004', 'Hen', 20);

create table LivestockProducts(
LivestockID char(4) not null,
LivestockProductID char(7) not null,
foreign key (LivestockProductID) references Products(ProductID),
foreign key (LivestockID) references Livestock(LivestockID)
);



insert into LivestockProducts values
('L001','PROD013'),
('L002', 'PROD014'),
('L003','PROD015'),
('L004', 'PROD016');

--CropCycle table
create table CropCycle(
CropcycleID char(5) primary key,
CropID char(7) not null,
PlotID char(4) not null,
PlantedDate date not null,
HarvestDate date not null,
Manager char(3) not null,
Quantity int not null,
Unit varchar(20) not null,
foreign key (CropID) references Crops(CropID),
foreign key (PlotID) references Plots(PlotID),
foreign key (Manager) references Users(UserID)
);

insert into CropCycle values
('CC001', 'PROD002', 'P001', '2026-06-01', '2026-10-29', '003', 100,'g'),
('CC002', 'PROD001', 'P003', '2026-06-01', '2026-09-29', '003', 500, 'g'),
('CC003', 'PROD003', 'P002', '2026-06-01', '2026-11-28', '004', 300, 'g'),
('CC004', 'PROD004', 'P005', '2026-06-01', '2027-06-01', '003', 300, 'g'),
('CC005', 'PROD005', 'P006', '2026-06-01', '2026-09-09', '004', 600, 'g'),
('CC006', 'PROD006', 'P007', '2026-06-01', '2026-08-30', '004', 700, 'g');

--Crop production: Quantity is how much was harvested, in grams (the unit of the crops in the inventory).
--HarvestDate = PlantedDate + the crop's GrowthDuration. The harvested amount is added to the inventory.


--Inventory table
create table Inventory(
ProductID char(7) primary key,
Quantity int not null,
Unit varchar(20) not null,
LastUpdated date not null,
foreign key (ProductID) references Products(ProductID)
);

--Enough wheat, milk, eggs, strawberries and wheat flour to make Wheat Flour, Bread, Cheese,
--Butter, Yoghurt, Strawberry Jam and Strawberry Cake from their recipes
insert into Inventory values
('PROD001', 10000, 'g', '2026-06-01'),
('PROD002', 400, 'g', '2026-06-02'),
('PROD003', 1000, 'g', '2026-06-03'),
('PROD004', 500, 'g', '2026-06-01'),
('PROD012', 700, 'g', '2026-06-02'),
('PROD013', 10000, 'ml', '2026-06-03'),
('PROD014', 400, 'g', '2026-06-01'),
('PROD015', 1000, 'ml', '2026-06-02'),
('PROD007', 500, 'g', '2026-06-03'),
('PROD011', 3000, 'g', '2026-06-03'),
('PROD016', 30, 'unit', '2026-06-03'),
('PROD017', 2000, 'g', '2026-06-03');

--FarmProduction table
create table FarmProduction(
FarmProductionID char(5) primary key,
ProductID char(7) not null,
ProductionDate date not null,
Quantity int not null,
Unit varchar(20) not null,
foreign key (ProductID) references Products(ProductID)
);
 
insert into FarmProduction values
('FP001', 'PROD001', '2026-06-01', 300, 'g'),
('FP002', 'PROD002', '2026-06-02', 400, 'g'),
('FP003', 'PROD003', '2026-06-03', 1000, 'g'),
('FP004', 'PROD004', '2026-06-01', 500, 'g'),
('FP005', 'PROD012', '2026-06-02', 700, 'g'),
('FP006', 'PROD013', '2026-06-03', 300, 'ml'),
('FP007', 'PROD002', '2026-06-01', 400, 'g'),
('FP008', 'PROD003', '2026-06-02', 1000, 'g'),
('FP009', 'PROD004', '2026-06-01', 500, 'g');
 

--Recipe table
create table Recipe(
RecipeID char(4) primary key,
WorkstationID char(4) not null,
OutputProductID char(7) not null,
OutputProductQuantity int not null,
Unit varchar(20) not null,
foreign key (WorkstationID) references Workstations(WorkstationID),
foreign key (OutputProductID) references Products(ProductID)
);

insert into Recipe values
('R001', 'W005', 'PROD017', 1000, 'g'),
('R002', 'W005', 'PROD018', 1000, 'g'),
('R003', 'W003', 'PROD019', 1000, 'g'),
('R004', 'W001', 'PROD020', 1, 'unit'),
('R005', 'W002', 'PROD021', 1000, 'g'),
('R006', 'W002', 'PROD022', 1000, 'g'),
('R007', 'W004', 'PROD023', 1, 'jar'),
('R008', 'W004', 'PROD024', 1, 'jar'),
('R009', 'W004', 'PROD025', 1000, 'g'),
('R010', 'W005', 'PROD026', 1000, 'g'),
('R011', 'W005', 'PROD027', 1000, 'g'),
('R012', 'W002', 'PROD028', 1, 'litre'),
('R013', 'W003', 'PROD029', 1000, 'g'),
('R014', 'W001', 'PROD030', 1, 'unit');

--Production: which recipe was used (only workstation production uses a recipe, NULL otherwise)
--and which Manager recorded it (NULL for the sample production records above).
alter table FarmProduction add
RecipeID char(4) null foreign key references Recipe(RecipeID),
Manager char(3) null foreign key references Users(UserID);


--RecipeIngredient table
create table RecipeIngredient(
RecipeID char(4) not null,
IngredientProductID char(7) not null,
Quantity int not null,
Unit varchar(20) not null,
primary key (RecipeID, IngredientProductID),
foreign key (RecipeID) references Recipe(RecipeID),
foreign key (IngredientProductID) references Products(ProductID)
);

insert into RecipeIngredient values
('R001', 'PROD001', 2000, 'g'),
('R002', 'PROD002', 1500, 'g'),
('R003', 'PROD003', 1500, 'g'),
('R004', 'PROD017', 500, 'g'),
('R004', 'PROD013', 250, 'ml'),
('R004', 'PROD016', 1, 'unit'),
('R005', 'PROD013', 2000, 'ml'),
('R006', 'PROD013', 3000, 'ml'),
('R007', 'PROD011', 1000, 'g'),
('R007', 'PROD004', 500, 'g'),
('R008', 'PROD006', 1000, 'g'),
('R008', 'PROD007', 200, 'g'),
('R009', 'PROD012', 1200, 'g'),
('R010', 'PROD010', 1500, 'g'),
('R011', 'PROD005', 1500, 'g'),
('R012', 'PROD013', 1000, 'ml'),
('R013', 'PROD014', 1500, 'g'),
('R014', 'PROD017', 500, 'g'),
('R014', 'PROD011', 300, 'g'),
('R014', 'PROD016', 2, 'unit');


select * from Users;
select * from Plots;
select * from Products;
select * from Crops;
select * from Workstations;
select * from Livestock;
select * from LivestockProducts
select * from CropCycle;
select * from Inventory;
select * from FarmProduction;
select * from Recipe;
select * from RecipeIngredient;

